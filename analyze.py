"""Analyze a contract PDF for potential risks.

Usage:
    python analyze.py path/to/contract.pdf
"""
import os
import re
import sys
import time
import hashlib
import threading
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from google import genai
from google.genai import errors
from pydantic import BaseModel

from extract import extract_pages, looks_scanned, chunk_pages
from retrieve import retrieve_chunks
import httpx

load_dotenv()


MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODEL = "gemini-3.8-flash"
_client: genai.Client | None = None
_client_lock = threading.Lock()


def get_client() -> genai.Client:
    """Lazily initialize and return the Gemini client with thread safety."""
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                api_key = os.environ.get("GEMINI_API_KEY")
                if not api_key:
                    raise RuntimeError(
                        "GEMINI_API_KEY environment variable is not set. "
                        "Please set GEMINI_API_KEY to call the Gemini API."
                    )
                _client = genai.Client(api_key=api_key)
    return _client

CACHE_VERSION = "v1"
CACHE_DIR = Path(__file__).resolve().parent / ".clauseguard_cache"


def is_cache_enabled() -> bool:
    """Check whether on-disk caching is enabled."""
    return os.environ.get("ENABLE_CACHE", "true").lower() not in ("false", "0", "no")

class RiskFinding(BaseModel):
    found: bool
    severity: Literal["low", "medium", "high", "none"]
    quote: str          # exact text from the contract
    page: int           # page number where it appears (0 if not found)
    explanation: str    # plain-language reason, 1-2 sentences



RISK_CHECKS = {
    "termination": (
        "How either party can end the contract: notice period, "
        "termination for convenience, penalties for leaving early. "
        "Flag it if the window is unclear, one-sided, or very short."
    ),
    "liability": (
        "Limitation of liability, indemnification, and legal risk exposure. "
        "Flag unlimited liability, disproportionately high liability, a liability "
        "cap that protects only one party, one-sided indemnification, or fee-shifting "
        "and litigation expense clauses that require one party to reimburse or pay "
        "the other's attorney fees or enforcement costs."
    ),
    "auto_renewal": (
        "Automatic renewal clauses and cancellation requirements. "
        "Flag automatic renewal with a very short cancellation window, "
        "unclear renewal terms, or renewal that strongly favors one party."
    ),
    "payment_terms": (
        "Payment deadlines, late fees, deductions, and withholding. "
        "Flag unclear payment deadlines, excessive late fees, "
        "unilateral payment withholding, or terms that unfairly delay payment."
    ),
}


RETRIEVAL_QUERIES: dict[str, str] = {
    "termination": (
        "How can either party terminate or cancel the contract, "
        "and what notice period or penalties apply?"
    ),
    "liability": (
        "What clauses cover limitation of liability, damages, indemnification, "
        "legal fees, attorney fees, litigation expenses, or enforcement-cost reimbursement?"
    ),
    "auto_renewal": (
    "Does the contract automatically renew or extend after its initial "
    "term or expiration? Look for renewal periods, extensions of the "
    "agreement term, evergreen clauses, non-renewal notice deadlines, "
    "and clauses requiring either party to opt out of renewal."
    ),
    "payment_terms": (
        "What are the payment deadlines, deposits, late fees, "
        "and payment withholding terms?"
    ),
}



def generate_with_retries(model: str, prompt: str):
    """Retry temporary Gemini server and network failures."""
    delays = [5, 10, 20]

    for attempt in range(len(delays) + 1):
        try:
            return get_client().models.generate_content(
                model=model,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": RiskFinding,
                    "temperature": 0,
                },
            )

        except (errors.ServerError, httpx.TransportError) as error:
            if attempt == len(delays):
                raise

            wait = delays[attempt]
            print(
                f"{model} temporarily unavailable "
                f"({type(error).__name__}). "
                f"Retrying in {wait}s "
                f"(retry {attempt + 1}/{len(delays)})..."
            )
            time.sleep(wait)


def get_cache_path(prompt: str) -> Path:
    """Create a unique cache filename for this analysis request."""
    cache_input = f"{CACHE_VERSION}\n{MODEL}\n{FALLBACK_MODEL}\n{prompt}"

    cache_key = hashlib.sha256(
        cache_input.encode("utf-8")
    ).hexdigest()

    return CACHE_DIR / f"{cache_key}.json"


def load_cached_finding(path: Path) -> RiskFinding | None:
    """Load a cached finding, or return None if no valid cache exists or cache is disabled."""
    if not is_cache_enabled():
        return None
    try:
        return RiskFinding.model_validate_json(
            path.read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return None


def save_cached_finding(path: Path, finding: RiskFinding) -> None:
    """Save a successful finding to disk if cache is enabled."""
    if not is_cache_enabled():
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            finding.model_dump_json(indent=2),
            encoding="utf-8",
        )
    except OSError as error:
        print(f"Warning: could not save cache: {error}")



def check_risk(
    pages: list[dict],
    risk_name: str,
    description: str,
    context_chunks: list[dict] | None = None,
) -> RiskFinding:
    if context_chunks is None:
        # Baseline: send the full contract
        contract_text = "\n\n".join(
            f"[PAGE {p['page']}]\n{p['text']}" for p in pages
        )
    else:
        # Retrieval mode: send only the relevant chunks
        contract_text = "\n\n".join(
            f"[SECTION PAGES {chunk['pages']}]\n{chunk['text']}"
            for chunk in context_chunks
        )

    prompt = f"""You are reviewing a contract for risks on behalf of the weaker party
(a freelancer or tenant). Check ONLY for this risk: {risk_name}.

What to look for: {description}

Rules:
- Quote the contract text EXACTLY. Never invent or paraphrase the quote.
- Each section is labelled with the PDF page or pages it spans. A chunk
  labelled [SECTION PAGES [3, 4]] may contain text from page 3, page 4,
  or both.  Read the surrounding text to determine which page the quoted
  passage actually appears on.
- Return the exact PDF page number that contains the quoted text.  Do not
  assume the first page listed for a chunk is the page of the quote.
- If the clause does not exist in the provided context, set found=false, severity="none", page=0.
- Keep the explanation to 1-2 plain-language sentences.
- Do not infer a contractual consequence that the text does not explicitly
  establish. For example, permission to cancel "at any time by giving
  written notice" does not by itself mean cancellation requires no advance
  notice. If the contract does not specify a notice period, say that the
  notice period is unspecified.
- Distinguish the exact contract wording from your interpretation. Base every
  risk explanation on the provided text, and do not invent missing terms.

CONTRACT CONTEXT:
{contract_text}
"""

    cache_path = get_cache_path(prompt)
    cached_finding = load_cached_finding(cache_path)
    if cached_finding is not None:
        print(f"Cache hit: {risk_name}")
        return cached_finding

    print(f"Cache miss: {risk_name}. Calling Gemini...")
    try:
        response = generate_with_retries(MODEL, prompt)
    except errors.ClientError as primary_error:
        if getattr(primary_error, "code", None) != 429:
            raise
        raise RuntimeError(
            "Gemini API quota exhausted (HTTP 429). "
            "Please wait for the quota to reset or check your API limits."
        ) from primary_error
    except (errors.ServerError, httpx.TransportError) as primary_error:
        print(f"Primary model {MODEL} failed after retries: {primary_error}")
        print(f"Trying fallback model {FALLBACK_MODEL}...")
        try:
            response = generate_with_retries(FALLBACK_MODEL, prompt)
        except (errors.ServerError, httpx.TransportError) as fallback_error:
            print(f"Fallback model {FALLBACK_MODEL} failed after retries: {fallback_error}")
            raise RuntimeError(
                "Contract analysis failed: both Gemini models remained "
                "unavailable after retries. Please try again later."
            ) from fallback_error
        except errors.ClientError as fallback_error:
            if getattr(fallback_error, "code", None) == 429:
                raise RuntimeError(
                    "Gemini API quota exhausted on the fallback model (HTTP 429). "
                    "Please wait for the quota to reset or check your API limits."
                ) from fallback_error
            raise

    finding = response.parsed
    save_cached_finding(cache_path, finding)
    return finding





def verify_quote(pages: list[dict], finding: RiskFinding) -> bool:
    """Check whether the reported quote appears on the reported page."""
    if not finding.found:
        return True

    normalize = lambda text: re.sub(r"\s+", " ", text).strip()
    norm_quote = normalize(finding.quote)

    if not norm_quote:
        return False

    # Check reported page first
    page_text = next(
        (p["text"] for p in pages if p["page"] == finding.page),
        "",
    )
    if norm_quote in normalize(page_text):
        return True

    # Fallback: check if the exact quote appears on any other page
    for p in pages:
        if norm_quote in normalize(p.get("text", "")):
            finding.page = p["page"]
            return True

    return False




def get_severity_number(finding):
    severity_order = {
        "high": 0,
        "medium": 1,
        "low": 2
    }
    return severity_order.get(finding["severity"], 99)




def build_scorecard(findings: list[dict]) -> dict:
    detected = []

    for finding in findings:
        if finding["found"] and finding.get("quote_verified", False):
            detected.append(finding)

    detected.sort(key=get_severity_number)

    if len(detected) == 0:
        overall_risk = "no_findings"
    else:
        overall_risk = detected[0]["severity"]

    return {
        "overall_risk": overall_risk,
        "total_risks": len(detected),
        "findings": detected
    }



def run_analysis(
    pages: list[dict],
    context_chunks_by_risk: dict[str, list[dict]] | None = None,
) -> list[dict]:
    """Run risk analysis across all RISK_CHECKS in full-contract or retrieval mode.

    Parameters
    ----------
    pages : list[dict]
        Extracted pages from the contract.
    context_chunks_by_risk : dict[str, list[dict]] | None
        If provided, maps risk name to retrieved context chunks (Retrieval Mode).
        If None, passes context_chunks=None to evaluate against the entire contract (Full-Contract Mode).

    Returns
    -------
    list[dict]
        List of findings, each enriched with 'risk', 'quote_verified', and 'context_chars'.
    """
    findings = []
    for name, desc in RISK_CHECKS.items():
        context = context_chunks_by_risk.get(name) if context_chunks_by_risk else None

        # Measure the exact context size passed to the prompt
        if context is None:
            contract_text = "\n\n".join(f"[PAGE {p['page']}]\n{p['text']}" for p in pages)
        else:
            contract_text = "\n\n".join(
                f"[SECTION PAGES {chunk['pages']}]\n{chunk['text']}" for chunk in context
            )
        context_chars = len(contract_text)

        finding = check_risk(pages, name, desc, context_chunks=context)
        verified = verify_quote(pages, finding)

        if finding.found and not verified:
            print(f"WARNING: Quote verification failed for {name}")

        findings.append({
            "risk": name,
            **finding.model_dump(),
            "quote_verified": verified,
            "context_chars": context_chars,
        })
    return findings


def build_fake_findings(
    pages: list[dict],
    context_chunks_by_risk: dict[str, list[dict]] | None = None,
) -> list[dict]:
    """Generate deterministic, synthetic findings for testing without Gemini calls.

    These findings use synthetic fixtures for severities and explanations,
    grounding quotes in actual extracted page text where possible for verification.
    They do NOT represent genuine legal or risk assessments.
    """
    normalize = lambda text: re.sub(r"\s+", " ", text).strip()

    # Pre-compute normalized page text lookup: page_num -> normalized text
    page_texts: dict[int, str] = {
        p["page"]: normalize(p.get("text", "")) for p in pages if p.get("page")
    }

    # Deterministic fixtures for testing (synthetic severities across test spectrum)
    fixture_configs: dict[str, dict] = {
        "termination": {"target_found": True, "target_severity": "high"},
        "liability": {"target_found": True, "target_severity": "medium"},
        "auto_renewal": {"target_found": True, "target_severity": "low"},
        "payment_terms": {"target_found": False, "target_severity": "none"},
    }

    findings = []
    for name in RISK_CHECKS.keys():
        config = fixture_configs.get(
            name, {"target_found": False, "target_severity": "none"}
        )
        context = context_chunks_by_risk.get(name) if context_chunks_by_risk else None

        # Measure context size identically to run_analysis
        if context is None:
            contract_text = "\n\n".join(f"[PAGE {p['page']}]\n{p['text']}" for p in pages)
        else:
            contract_text = "\n\n".join(
                f"[SECTION PAGES {chunk['pages']}]\n{chunk['text']}" for chunk in context
            )
        context_chars = len(contract_text)

        found = False
        severity = "none"
        quote = ""
        quote_page = 0
        explanation = f"[SIMULATED] No risk detected for {name}."

        if config["target_found"]:
            candidate_chunks = context if context else []
            candidate_found = False

            # Search chunks for candidate sentences/clauses
            for chunk in candidate_chunks:
                chunk_text = chunk.get("text", "")
                chunk_pages = chunk.get("pages", [])

                # Split chunk text into candidate sentences or paragraphs
                lines = [line.strip() for line in chunk_text.split("\n") if line.strip()]
                for line in lines:
                    # Look for substantial lines (> 25 chars) that are not bare headings
                    if len(line) >= 25:
                        norm_line = normalize(line)
                        # Check each candidate page to determine exact page occurrence
                        for p_num in chunk_pages:
                            if p_num in page_texts and norm_line in page_texts[p_num]:
                                quote = line
                                quote_page = p_num
                                candidate_found = True
                                break
                    if candidate_found:
                        break
                if candidate_found:
                    break

            # Fallback to searching pages directly if no candidate chunk quote matched
            if not candidate_found:
                for p in pages:
                    p_num = p["page"]
                    p_text = p.get("text", "")
                    for line in [l.strip() for l in p_text.split("\n") if l.strip()]:
                        if len(line) >= 25:
                            quote = line
                            quote_page = p_num
                            candidate_found = True
                            break
                    if candidate_found:
                        break

            if candidate_found:
                found = True
                severity = config["target_severity"]
                explanation = (
                    f"[SIMULATED] Deterministic test finding for {name}. "
                    f"Identified test clause on page {quote_page}."
                )
            else:
                # If a valid quote could not be found, return a not-found result
                found = False
                severity = "none"
                quote = ""
                quote_page = 0
                explanation = f"[SIMULATED] Could not extract quote; returning not-found for {name}."

        finding_obj = RiskFinding(
            found=found,
            severity=severity,
            quote=quote,
            page=quote_page,
            explanation=explanation,
        )
        verified = verify_quote(pages, finding_obj)

        findings.append({
            "risk": name,
            **finding_obj.model_dump(),
            "quote_verified": verified,
            "context_chars": context_chars,
        })

    return findings


def format_comparison(full_findings: list[dict], rag_findings: list[dict]) -> str:
    """Format side-by-side comparison of full-contract vs retrieval mode findings."""
    lines = [
        "",
        "=" * 92,
        "CLAUSEGUARD DAY 3: FULL-CONTRACT VS RETRIEVAL MODE COMPARISON",
        "=" * 92,
        f"{'Risk Category':15s} | {'Mode':14s} | {'Found':5s} | {'Severity':8s} | {'Page':4s} | {'Verified':8s} | {'Context Chars':13s} | {'Reduction':9s}",
        "-" * 92,
    ]

    rag_by_risk = {f["risk"]: f for f in rag_findings}

    for full in full_findings:
        name = full["risk"]
        rag = rag_by_risk.get(name, {})

        full_chars = full.get("context_chars", 0)
        rag_chars = rag.get("context_chars", 0)
        reduction_str = f"{(1 - rag_chars / full_chars) * 100:.1f}%" if full_chars > 0 else "N/A"

        # Full Contract row
        lines.append(
            f"{name:15s} | {'Full Contract':14s} | {str(full.get('found')):5s} | {full.get('severity', 'none'):8s} | "
            f"{full.get('page', 0):4d} | {str(full.get('quote_verified')):8s} | {full_chars:13,d} | {'-':9s}"
        )
        # Retrieval row
        lines.append(
            f"{'':15s} | {'Retrieval':14s} | {str(rag.get('found')):5s} | {rag.get('severity', 'none'):8s} | "
            f"{rag.get('page', 0):4d} | {str(rag.get('quote_verified')):8s} | {rag_chars:13,d} | {reduction_str:9s}"
        )
        lines.append("-" * 92)

    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python analyze.py path/to/contract.pdf [--compare]")

    # Parse arguments
    args = sys.argv[1:]
    compare_mode = "--compare" in args
    pdf_args = [arg for arg in args if arg != "--compare"]

    if not pdf_args:
        sys.exit("Usage: python analyze.py path/to/contract.pdf [--compare]")

    pdf_path = pdf_args[0]
    pages = extract_pages(pdf_path)

    if looks_scanned(pages):
        sys.exit("This looks like a scanned PDF. Only text-based PDFs are supported.")

    # -----------------------------------------------------------------------
    # Retrieval: chunk the contract once, then embed + index once for all
    # risk queries.  retrieve_chunks() loads the model and builds the FAISS
    # index a single time regardless of how many queries are passed.
    # -----------------------------------------------------------------------
    chunks = chunk_pages(pages)

    # Map every risk name to its retrieval query and fetch top-4 chunks per
    # query in one call.  The returned dict is keyed by query string.
    query_to_risk: dict[str, str] = {q: name for name, q in RETRIEVAL_QUERIES.items()}
    retrieved_by_query = retrieve_chunks(chunks, list(RETRIEVAL_QUERIES.values()), top_k=4)

    # Re-key by risk name for convenient lookup in the loop below.
    retrieved: dict[str, list[dict]] = {
        query_to_risk[query]: hits
        for query, hits in retrieved_by_query.items()
    }

    try:
        if compare_mode:
            print("\n=== RUNNING MODE 1: FULL CONTRACT BASELINE ===")
            full_findings = run_analysis(pages, context_chunks_by_risk=None)

            print("\n=== RUNNING MODE 2: RETRIEVAL (RAG) ===")
            rag_findings = run_analysis(pages, context_chunks_by_risk=retrieved)

            print(format_comparison(full_findings, rag_findings))

            print("\n=== FULL CONTRACT SCORECARD ===")
            print(build_scorecard(full_findings))

            print("\n=== RETRIEVAL SCORECARD ===")
            print(build_scorecard(rag_findings))
        else:
            findings = run_analysis(pages, context_chunks_by_risk=retrieved)
            scorecard = build_scorecard(findings)
            print("\n=== CLAUSEGUARD SCORECARD ===")
            print(scorecard)

    except RuntimeError as error:
        sys.exit(str(error))
