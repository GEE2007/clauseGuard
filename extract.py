"""Day 2: pull text out of a contract PDF, keeping page numbers.

Usage:
    python extract.py path/to/contract.pdf
"""
import sys

import pdfplumber


def extract_pages(pdf_path: str) -> list[dict]:
    """Return [{'page': 1, 'text': '...'}, ...] for a text-based PDF."""
    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = (page.extract_text() or "").strip()
            pages.append({"page": i, "text": text})
    return pages


def chunk_pages(pages: list[dict], max_chars: int = 3000) -> list[dict]:
    """Split each page into chunks, keeping the page number on every chunk.

    Simple paragraph-based chunking. Good enough to start; improve later
    (e.g. split on clause numbers like '7.1', 'Section 4').
    """
    chunks = []
    for p in pages:
        current = ""
        for para in p["text"].split("\n\n"):
            if len(current) + len(para) > max_chars and current:
                chunks.append({"page": p["page"], "text": current.strip()})
                current = ""
            current += para + "\n\n"
        if current.strip():
            chunks.append({"page": p["page"], "text": current.strip()})
    return chunks


def looks_scanned(pages: list[dict]) -> bool:
    """If almost no text came out, the PDF is probably a scan (not supported)."""
    total = sum(len(p["text"]) for p in pages)
    return total < 200


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python extract.py path/to/contract.pdf")

    pages = extract_pages(sys.argv[1])
    if looks_scanned(pages):
        sys.exit("This looks like a scanned PDF. Only text-based PDFs are supported.")

    chunks = chunk_pages(pages)
    print(f"{len(pages)} pages -> {len(chunks)} chunks")
    for c in chunks[:3]:
        print(f"\n--- page {c['page']} ---\n{c['text'][:400]}")