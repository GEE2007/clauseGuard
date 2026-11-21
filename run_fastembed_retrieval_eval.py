"""Re-run the held-out retrieval evaluation with the CURRENT pipeline
(extract_pages -> chunk_pages -> FastEmbed -> FAISS) so the 9/10 result can be
compared against the earlier SentenceTransformers run.

Run from the clauseGuard folder with the venv active:
    python run_fastembed_retrieval_eval.py

Matching is a heuristic: a chunk counts as containing the target clause if it
shares at least one verbatim run of SHINGLE words with the ground-truth
clause_text (after lowercasing and stripping punctuation). Always eyeball the
previews it prints for rows whose result differs from the baseline.
"""
import csv
import io
import re
from pathlib import Path

from extract import chunk_pages, extract_pages
from retrieve import retrieve_chunks

try:
    from analyze import RETRIEVAL_QUERIES
except ImportError:
    from main import RETRIEVAL_QUERIES

GROUND_TRUTH = Path("ground_truth_heldout.csv")
CONTRACT_DIR = Path("sample_contracts")
OUT_CSV = Path("retrieval_fastembed_results.csv")
TOP_K = 10    # look past 4 so a "rank 5" miss still shows its rank
SHINGLE = 8   # consecutive words that must match to count a chunk as a hit

# From retrieval_eval.md (SentenceTransformers run): (rank, similarity)
GOV = "General Terms v1.0 (HTML) - GOV.UK.pdf"
GSC = "General-Standard-Conditions-of-Contract.pdf"
FREE = "Sample Contract_ Freelance Writer Contract _ Kernochan.pdf"
ONLINE = "Sample Contract_ On-line publication (2) _ Kernochan.pdf"
BASELINE = {
    (GOV, "termination"): (3, 0.5955),
    (GOV, "liability"): (1, 0.6287),
    (GOV, "payment_terms"): (5, 0.4190),   # the one miss
    (GSC, "termination"): (1, 0.6966),
    (GSC, "liability"): (1, 0.5367),
    (GSC, "payment_terms"): (4, 0.4012),
    (FREE, "liability"): (1, 0.3159),
    (FREE, "payment_terms"): (1, 0.3250),
    (ONLINE, "liability"): (1, 0.5797),
    (ONLINE, "payment_terms"): (1, 0.4731),
}


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def shingles(clause_text: str) -> set[str]:
    out = set()
    for fragment in re.split(r"\.\.\.|\u2026", clause_text):
        words = norm(fragment).split()
        for i in range(len(words) - SHINGLE + 1):
            out.add(" ".join(words[i:i + SHINGLE]))
    return out


def read_rows() -> list[dict]:
    raw = GROUND_TRUTH.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    return list(csv.DictReader(io.StringIO(text, newline="")))


def fmt(rank, score) -> str:
    if rank is None:
        return f"not in top {TOP_K}"
    return f"rank {rank} ({score:.4f})"


def main() -> None:
    rows = [r for r in read_rows() if r["label"].strip().lower() == "yes"]
    chunk_cache: dict[str, list[dict]] = {}
    results = []
    hits4 = 0
    review = []

    for r in rows:
        cid, risk = r["contract_id"], r["risk_type"]
        if cid not in chunk_cache:
            pages = extract_pages(str(CONTRACT_DIR / cid))
            chunk_cache[cid] = chunk_pages(pages)
        query = RETRIEVAL_QUERIES[risk]
        matches = retrieve_chunks(chunk_cache[cid], [query], TOP_K)[query]

        targets = shingles(r["clause_text"])
        rank = score = None
        for i, m in enumerate(matches, 1):
            text = norm(m["text"])
            if any(s in text for s in targets):
                rank, score = i, m["similarity"]
                break

        old = BASELINE.get((cid, risk))
        hit = rank is not None and rank <= 4
        hits4 += hit
        old_hit = old is not None and old[0] <= 4
        note = "" if targets else "clause_text has no 8-word run; check manually"
        print(f"{cid[:42]:42} {risk:14} old {fmt(*old) if old else 'n/a':22} "
              f"new {fmt(rank, score)} {note}")
        if hit != old_hit or not targets:
            review.append((cid, risk, matches[:4]))
        results.append({
            "contract_id": cid, "risk_type": risk,
            "old_rank": old[0] if old else "", "old_similarity": old[1] if old else "",
            "new_rank": rank or "", "new_similarity": f"{score:.4f}" if score else "",
            "hit_top4": hit,
        })

    print(f"\nTop-4 hit rate with FastEmbed pipeline: {hits4}/{len(rows)}")
    print("Earlier SentenceTransformers run:        9/10")

    for cid, risk, top4 in review:
        print(f"\n--- Check manually: {cid} / {risk} ---")
        for i, m in enumerate(top4, 1):
            print(f"  #{i} sim {m['similarity']:.4f} page {m['page']}: "
                  f"{m['text'][:160].strip()!r}")

    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    print(f"\nSaved {OUT_CSV}")


if __name__ == "__main__":
    main()