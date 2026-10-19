"""Extract text from contract PDFs while preserving page numbers.

Usage:
    python extract.py path/to/contract.pdf
"""
import re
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


# ---------------------------------------------------------------------------
# Heading detection
# ---------------------------------------------------------------------------

# Matches numbered section headings in the forms observed across sample PDFs.
#
# Three alternating branches cover the observed formats:
#
# Branch 1 – dot notation (example.pdf):
#   "1. 1. Parties"          – number repeated after a dot-space
#   "3.3. Timeline …"        – sub-number immediately after the dot
#   "8. 8. Cancellation …"   – same, with a space before the repeated number
#   "11.11. Portfolio …"     – two-digit sub-number
#   "17. Disclaimer"         – plain  N. Title
#
#   Pattern:  ^\d+\.(?:\d+\.)?\s+(?:\d+\.\s*)?\S
#   ^            start of stripped line
#   \d+          one or more digits (the section number)
#   \.           literal dot after the first number
#   (?:\d+\.)?   optional sub-number digits+dot  (e.g. the "3." in "3.3.")
#   \s+          required whitespace
#   (?:\d+\.\s*)?optional repeated "N." (the second "1." in "1. 1. Parties")
#   \S           at least one non-whitespace char (rejects bare "3.")
# Branch 2 – paren notation (Model-Contract-Freelance.pdf):
#   "2) SCOPE OF WORK"
#   "3) PAYMENT"
#
#   Pattern:  ^\d+\)\s+\S
#   ^            start of stripped line
#   \d+          one or more digits
#   \)           literal closing parenthesis
#   \s+          required whitespace
#   \S           at least one non-whitespace title char (rejects bare "2)")
#
# Branch 3 – all-caps keyword with colon (Model-Contract-Freelance.pdf):
#   "OPTIONAL: LATE PAYMENT"
#   "OPTIONAL: DURATION, MODIFICATION, OR TERMINATION OF AGREEMENT"
#
#   Pattern:  ^[A-Z]{2,}:\s+\S
#   ^            start of stripped line
#   [A-Z]{2,}    two or more uppercase ASCII letters  (e.g. OPTIONAL, NOTE)
#                the {2,} floor avoids matching single-letter abbreviations
#   :            literal colon
#   \s+          required whitespace (rejects "OPTIONAL:" with nothing after)
#   \S           at least one non-whitespace title char
#
_HEADING_RE = re.compile(
    r"^\d+\.(?:\d+\.)?\s+(?:\d+\.\s*)?\S"   # branch 1: N. or N.N. notation
    r"|^\d+\)\s+\S"                           # branch 2: N) notation
    r"|^[A-Z]{2,}:\s+\S"                     # branch 3: KEYWORD: notation
)


def _is_heading(line: str) -> bool:
    """Return True if *line* looks like a numbered section heading."""
    return bool(_HEADING_RE.match(line.strip()))


# ---------------------------------------------------------------------------
# Oversized-section splitter
# ---------------------------------------------------------------------------

def _split_oversized(
    text: str,
    page_nums: list[int],
    max_chars: int,
) -> list[dict]:
    """Break *text* into sub-chunks of at most *max_chars* characters.

    Strategy (two-level):
    1. Prefer splitting on blank lines (``\\n\\n``) – keeps paragraphs intact.
    2. If an individual paragraph is itself longer than *max_chars*, hard-slice
       it into ``max_chars``-sized pieces so the guarantee always holds.

    Each sub-chunk carries the same *page_nums* provenance because line-to-page
    mapping is lost once lines have been merged into a section buffer.

    Returns a list of chunk dicts (same schema as chunk_pages output).
    """
    def _make_chunk(t: str) -> dict:
        """Wrap stripped text in the standard chunk schema."""
        return {"page": page_nums[0], "pages": page_nums, "text": t.strip()}

    def _hard_split(s: str) -> list[dict]:
        """Slice *s* into pieces of at most *max_chars* chars and emit each."""
        return [_make_chunk(s[i : i + max_chars]) for i in range(0, len(s), max_chars)]

    sub_chunks: list[dict] = []
    current = ""

    for para in text.split("\n\n"):
        if len(para) > max_chars:
            # This paragraph alone exceeds the limit.
            # Flush whatever we have accumulated first, then hard-split the paragraph.
            if current.strip():
                sub_chunks.append(_make_chunk(current))
                current = ""
            sub_chunks.extend(_hard_split(para))
        else:
            candidate = (current + para + "\n\n") if current else (para + "\n\n")
            if len(candidate) > max_chars and current:
                # Adding this paragraph would overflow – flush current, start fresh.
                sub_chunks.append(_make_chunk(current))
                current = para + "\n\n"
            else:
                current = candidate

    if current.strip():
        sub_chunks.append(_make_chunk(current))

    return sub_chunks


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def chunk_pages(pages: list[dict], max_chars: int = 3000) -> list[dict]:
    """Return clause-aware chunks from *pages*, one chunk per detected section.

    Behaviour
    ---------
    * Numbered section headings (detected by ``_is_heading``) each start a new
      chunk so the heading and its body are never split across chunks.
    * Each chunk carries ``page`` (first page, int – backward-compatible) and
      ``pages`` (sorted list of all pages that contributed lines – provenance).
    * Text before the first heading is emitted as a preamble chunk so nothing
      is silently discarded.
    * If a document has no recognised headings the whole text is treated as one
      preamble and the ``max_chars`` guard still applies.
    * Sections longer than ``max_chars`` are split at paragraph boundaries
      (``\\n\\n``) rather than silently passed through oversized.
    """
    # ------------------------------------------------------------------
    # Phase 1 – build a flat stream of (page_number, line) pairs
    # ------------------------------------------------------------------
    line_stream: list[tuple[int, str]] = []
    for p in pages:
        for line in p["text"].split("\n"):
            line_stream.append((p["page"], line))

    # ------------------------------------------------------------------
    # Phase 2 – walk line-by-line, splitting on headings
    # ------------------------------------------------------------------
    # Each section is represented as:
    #   {"lines": [str, ...], "page_nums": [int, ...]}
    sections: list[dict] = []

    current_lines: list[str] = []
    current_pages: list[int] = []

    for page_num, line in line_stream:
        if _is_heading(line):
            # Flush the buffer accumulated so far.
            if current_lines:
                sections.append({
                    "lines": current_lines,
                    "page_nums": sorted(set(current_pages)),
                })
            # Start a new buffer for this section.
            current_lines = [line]
            current_pages = [page_num]
        else:
            current_lines.append(line)
            if page_num not in current_pages:
                current_pages.append(page_num)

    # ------------------------------------------------------------------
    # Phase 3 – flush the final buffer
    # ------------------------------------------------------------------
    if current_lines:
        sections.append({
            "lines": current_lines,
            "page_nums": sorted(set(current_pages)),
        })

    # ------------------------------------------------------------------
    # Phase 4 – build chunks, enforcing max_chars
    # ------------------------------------------------------------------
    chunks: list[dict] = []
    for sec in sections:
        text = "\n".join(sec["lines"]).strip()
        if not text:
            continue
        page_nums = sec["page_nums"]
        if len(text) <= max_chars:
            chunks.append({
                "page": page_nums[0],
                "pages": page_nums,
                "text": text,
            })
        else:
            # Section exceeds max_chars – split at paragraph boundaries.
            chunks.extend(_split_oversized(text, page_nums, max_chars))

    return chunks


def looks_scanned(pages: list[dict]) -> bool:
    """how much text was extracted from the PDF.If almost no text came out, the PDF is probably a scan (not supported)."""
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
        print(f"\n--- page {c['page']} (pages {c['pages']}) ---\n{c['text'][:400]}")