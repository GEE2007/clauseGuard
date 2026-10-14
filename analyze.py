"""Analyze a contract PDF for potential risks.

Usage:
    python analyze.py path/to/contract.pdf
"""
import os
import sys
from typing import Literal

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel

from extract import extract_pages, looks_scanned
import re
import time
from google.genai import errors
load_dotenv()

# Model names change over time. If this one errors, check AI Studio for the
# current fast model and update it here.
MODEL = "gemini-3.8-flash"
FALLBACK_MODEL = "gemini-3.5-flash"
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])


class RiskFinding(BaseModel):
    found: bool
    severity: Literal["low", "medium", "high", "none"]
    quote: str          # exact text from the contract
    page: int           # page number where it appears (0 if not found)
    explanation: str    # plain-language reason, 1-2 sentences


# The fixed checklist. Start with ONE (termination), get it reliable,
# then uncomment/add the rest.
RISK_CHECKS = {
    "termination": "How either party can end the contract: notice period, "
                   "termination for convenience, penalties for leaving early. "
                   "Flag it if the window is unclear, one-sided, or very short.",
    # "liability": "Limitation of liability. Flag unlimited liability or one-sided caps.",
    # "auto_renewal": "Automatic renewal clauses and how hard it is to cancel.",
    # "payment_terms": "Payment deadlines, late fees, and conditions for non-payment.",
    # "ip_ownership": "Who owns the work/IP created. Flag overly broad assignment.",
    # "non_compete": "Non-compete or exclusivity restrictions.",
    # "indemnity": "Indemnification obligations. Flag one-sided or unlimited.",
    # "dispute_resolution": "Arbitration, jurisdiction, governing law.",
}


def check_risk(pages: list[dict], risk_name: str, description: str) -> RiskFinding:
    # A 20-page contract fits in the context window, so for now we send all of it
    # with page markers. Later: retrieve only relevant chunks (RAG) per risk type.
    contract_text = "\n\n".join(f"[PAGE {p['page']}]\n{p['text']}" for p in pages)

    prompt = f"""You are reviewing a contract for risks on behalf of the weaker party
(a freelancer or tenant). Check ONLY for this risk: {risk_name}.

What to look for: {description}

Rules:
- Quote the contract text EXACTLY. Never invent or paraphrase the quote.
- Use the [PAGE n] markers to report the page number.
- If the clause does not exist, set found=false, severity="none", page=0.
- Keep the explanation to 1-2 plain-language sentences.

CONTRACT:
{contract_text}
"""
    
    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": RiskFinding,
            },
        )
    
    except Exception as error:
        print(f"Primary model failed: {error}")
        print(f"Trying fallback model: {FALLBACK_MODEL}")

        
    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": RiskFinding,
                "temperature": 0,
            },
        )

    except errors.ServerError as error:
        print(f"Primary model failed: {error}")
        print(f"Waiting 5 seconds before trying {FALLBACK_MODEL}...")
        time.sleep(5)

        try:
            response = client.models.generate_content(
                model=FALLBACK_MODEL,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": RiskFinding,
                    "temperature": 0,
                },
            )
        except errors.ServerError as fallback_error:
            raise RuntimeError(
                "Contract analysis failed: both Gemini models are unavailable. "
                "Please try again later."
            ) from fallback_error



    return response.parsed


def verify_quote(pages: list[dict], finding: RiskFinding) -> bool:
    """Check whether the reported quote appears on the reported page."""
    if not finding.found:
        return True

    page_text = next(
        (p["text"] for p in pages if p["page"] == finding.page),
        "",
    )

    # Ignore differences in spaces and line breaks.
    normalize = lambda text: re.sub(r"\s+", " ", text).strip()

    return normalize(finding.quote) in normalize(page_text)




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



if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python analyze.py path/to/contract.pdf")

    pages = extract_pages(sys.argv[1])

    if looks_scanned(pages):
        sys.exit("This looks like a scanned PDF. Only text-based PDFs are supported.")

    findings = []

    
    
    try:
        for name, desc in RISK_CHECKS.items():
            finding = check_risk(pages, name, desc)
            verified = verify_quote(pages, finding)

            if finding.found and not verified:
                print(f"WARNING: Quote verification failed for {name}")

            findings.append({
                "risk": name,
                **finding.model_dump(),
                "quote_verified": verified
            })

    except RuntimeError as error:
        sys.exit(str(error))

    scorecard = build_scorecard(findings)

    print("\n=== CLAUSEGUARD SCORECARD ===")
    print(scorecard)
