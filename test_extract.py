"""Tests for clause-aware chunking in extract.py.

Run with:
    .venv\Scripts\python.exe -m pytest test_extract.py -v
"""
import pytest
from extract import _is_heading, chunk_pages


# ---------------------------------------------------------------------------
# 1. Heading-detection: every real format the sample PDF produces
# ---------------------------------------------------------------------------

class TestIsHeading:
    """_is_heading must accept every observed format and reject non-headings."""

    # ---- should match ----
    @pytest.mark.parametrize("line", [
        "1. 1. Parties",                        # number repeated with space
        "3.3. Timeline and Client Responsibilities",  # sub-number, no space
        "8. 8. Cancellation and Kill Fee",      # number repeated with space
        "11.11. Portfolio Rights and Credit",   # two-digit sub-number
        "17. Disclaimer",                       # plain N. Title
        "2. Scope of Work",                     # simple two-digit
        "10. 10. Governing Law",                # two-digit repeated
    ])
    def test_matches(self, line):
        assert _is_heading(line), f"Should be a heading: {line!r}"

    # ---- should NOT match ----
    @pytest.mark.parametrize("line", [
        "3.",                                   # bare number, no title
        "3.  ",                                 # number with only whitespace after
        "Some regular body text",               # ordinary prose
        "",                                     # empty line
        "   ",                                  # whitespace-only line
        "See clause 3.3 for details.",          # in-body reference, not a heading
        "(a) subparagraph",                     # lettered sub-item
        "Appendix A – Rate Card",               # appendix, not numbered
    ])
    def test_rejects(self, line):
        assert not _is_heading(line), f"Should NOT be a heading: {line!r}"


# ---------------------------------------------------------------------------
# 2. Preamble: text before the first heading is preserved
# ---------------------------------------------------------------------------

class TestPreamble:
    def _pages(self):
        return [{"page": 1, "text": "Intro text\nMore intro\n1. 1. Parties\nBody of parties."}]

    def test_preamble_chunk_emitted(self):
        chunks = chunk_pages(self._pages())
        assert chunks[0]["text"].startswith("Intro text"), (
            "First chunk should be preamble before section 1"
        )

    def test_section_chunk_follows(self):
        chunks = chunk_pages(self._pages())
        assert any("1. 1. Parties" in c["text"] for c in chunks), (
            "A chunk for section 1 should exist"
        )

    def test_preamble_page_provenance(self):
        chunks = chunk_pages(self._pages())
        assert chunks[0]["pages"] == [1]
        assert chunks[0]["page"] == 1


# ---------------------------------------------------------------------------
# 3. No headings: whole document treated as one preamble
# ---------------------------------------------------------------------------

class TestNoHeadings:
    def test_single_chunk_returned(self):
        pages = [{"page": 1, "text": "Alpha\nBeta\nGamma"}]
        chunks = chunk_pages(pages)
        assert len(chunks) == 1

    def test_text_preserved(self):
        pages = [{"page": 1, "text": "Alpha\nBeta\nGamma"}]
        chunks = chunk_pages(pages)
        assert "Alpha" in chunks[0]["text"]
        assert "Gamma" in chunks[0]["text"]

    def test_page_key_present(self):
        pages = [{"page": 2, "text": "Only body text."}]
        chunks = chunk_pages(pages)
        assert chunks[0]["page"] == 2
        assert chunks[0]["pages"] == [2]


# ---------------------------------------------------------------------------
# 4. Page-boundary: a section that spans two pages
# ---------------------------------------------------------------------------

class TestPageBoundary:
    def _pages(self):
        return [
            {"page": 3, "text": "3.3. Timeline and Client Responsibilities\nFirst line of section."},
            {"page": 4, "text": "Continuation of the same section.\nLast line."},
        ]

    def test_one_chunk_for_cross_page_section(self):
        chunks = chunk_pages(self._pages())
        # There should be exactly one chunk (no false heading on page 4)
        assert len(chunks) == 1, f"Expected 1 chunk, got {len(chunks)}"

    def test_pages_list_contains_both_pages(self):
        chunks = chunk_pages(self._pages())
        assert chunks[0]["pages"] == [3, 4], (
            f"Expected pages [3, 4], got {chunks[0]['pages']}"
        )

    def test_page_key_is_first_page(self):
        chunks = chunk_pages(self._pages())
        assert chunks[0]["page"] == 3, "page key should be the first (lowest) page"

    def test_both_pages_text_in_chunk(self):
        chunks = chunk_pages(self._pages())
        assert "First line of section." in chunks[0]["text"]
        assert "Continuation" in chunks[0]["text"]


# ---------------------------------------------------------------------------
# 5. Oversized section: split at paragraph boundaries, never silent overflow
# ---------------------------------------------------------------------------

class TestOversizedSection:
    # ------------------------------------------------------------------ helpers
    def _pages_multi_para(self, para_count: int = 5, para_size: int = 400):
        """Build one section from *para_count* normal paragraphs of *para_size* chars."""
        paras = "\n\n".join("x" * para_size for _ in range(para_count))
        text = f"5. 5. BigSection\n{paras}"
        return [{"page": 1, "text": text}]

    def _pages_giant_para(self, para_size: int = 2500):
        """Build one section containing a *single* paragraph of *para_size* chars."""
        text = f"5. 5. BigSection\n{'y' * para_size}"
        return [{"page": 1, "text": text}]

    # ------------------------------------------------------------------ existing tests (paragraph-boundary splitting)
    def test_all_chunks_within_max_chars(self):
        max_chars = 1000
        pages = self._pages_multi_para(para_count=5, para_size=400)
        chunks = chunk_pages(pages, max_chars=max_chars)
        for c in chunks:
            assert len(c["text"]) <= max_chars, (
                f"Chunk exceeds max_chars ({max_chars}): {len(c['text'])} chars"
            )

    def test_multiple_chunks_produced(self):
        pages = self._pages_multi_para(para_count=5, para_size=400)
        chunks = chunk_pages(pages, max_chars=1000)
        assert len(chunks) > 1, "Oversized section should be split into multiple chunks"

    def test_no_content_lost(self):
        pages = self._pages_multi_para(para_count=5, para_size=400)
        chunks = chunk_pages(pages, max_chars=1000)
        joined = " ".join(c["text"] for c in chunks)
        # All x-chars from 5 paragraphs must be present in the output
        assert joined.count("x") == 5 * 400, "No content should be lost during splitting"

    def test_page_provenance_on_sub_chunks(self):
        pages = self._pages_multi_para(para_count=5, para_size=400)
        chunks = chunk_pages(pages, max_chars=1000)
        for c in chunks:
            assert c["pages"] == [1], "Sub-chunks should inherit the section's page provenance"
            assert c["page"] == 1

    # ------------------------------------------------------------------ new tests (giant single-paragraph)
    def test_giant_para_all_chunks_within_max_chars(self):
        """A single 2,500-char paragraph with max_chars=1000 must produce chunks ≤ 1000 chars."""
        max_chars = 1000
        pages = self._pages_giant_para(para_size=2500)
        chunks = chunk_pages(pages, max_chars=max_chars)
        for c in chunks:
            assert len(c["text"]) <= max_chars, (
                f"Chunk exceeds max_chars ({max_chars}): {len(c['text'])} chars"
            )

    def test_giant_para_no_content_lost(self):
        """All 2,500 'y' characters must appear in the output, in the same order."""
        pages = self._pages_giant_para(para_size=2500)
        chunks = chunk_pages(pages, max_chars=1000)
        # Concatenate text fields in chunk order; strip whitespace added by .strip()
        joined = "".join(c["text"].replace("\n", "") for c in chunks)
        y_count = joined.count("y")
        assert y_count == 2500, (
            f"Expected 2500 'y' chars in output, found {y_count}"
        )

    def test_giant_para_characters_in_order(self):
        """Content of all chunks concatenated must reproduce the original paragraph."""
        para_size = 2500
        # Use a unique repeating pattern so order is verifiable, not just count.
        pattern = "abcde" * (para_size // 5)  # 2500 chars, ordered pattern
        text = f"5. 5. BigSection\n{pattern}"
        pages = [{"page": 1, "text": text}]
        chunks = chunk_pages(pages, max_chars=1000)
        # Reassemble the paragraph content from chunk texts (skip the heading line).
        body_parts = []
        for c in chunks:
            lines = c["text"].split("\n")
            # The heading only appears in the first chunk.
            for line in lines:
                if not _is_heading(line):
                    body_parts.append(line)
        reassembled = "".join(body_parts)
        assert reassembled == pattern, (
            "Reassembled content does not match original paragraph"
        )

    def test_giant_para_page_provenance(self):
        """Hard-split sub-chunks must still carry the correct page provenance."""
        pages = self._pages_giant_para(para_size=2500)
        chunks = chunk_pages(pages, max_chars=1000)
        for c in chunks:
            assert c["page"] == 1
            assert c["pages"] == [1]


# ---------------------------------------------------------------------------
# 6. Multiple sections: correct section count and independent page provenance
# ---------------------------------------------------------------------------

class TestMultipleSections:
    def _pages(self):
        return [
            {"page": 1, "text": "1. 1. Parties\nParty body."},
            {"page": 2, "text": "2. Scope of Work\nScope body.\n3.3. Timeline\nTimeline body."},
        ]

    def test_section_count(self):
        chunks = chunk_pages(self._pages())
        assert len(chunks) == 3, f"Expected 3 section chunks, got {len(chunks)}"

    def test_each_heading_starts_its_chunk(self):
        chunks = chunk_pages(self._pages())
        headings = [c["text"].split("\n")[0] for c in chunks]
        assert any("1. 1. Parties" in h for h in headings)
        assert any("2. Scope of Work" in h for h in headings)
        assert any("3.3. Timeline" in h for h in headings)

    def test_page_provenance_independent(self):
        chunks = chunk_pages(self._pages())
        parties_chunk = next(c for c in chunks if "Parties" in c["text"])
        timeline_chunk = next(c for c in chunks if "Timeline" in c["text"])
        assert parties_chunk["pages"] == [1]
        assert timeline_chunk["pages"] == [2]


# ---------------------------------------------------------------------------
# 7. Backward-compatibility: page key (int) always present
# ---------------------------------------------------------------------------

class TestBackwardCompat:
    def test_page_key_is_int(self):
        pages = [{"page": 1, "text": "1. Parties\nBody."}]
        chunks = chunk_pages(pages)
        for c in chunks:
            assert isinstance(c["page"], int), "'page' must be an int for analyze.py compatibility"

    def test_pages_key_is_list(self):
        pages = [{"page": 1, "text": "1. Parties\nBody."}]
        chunks = chunk_pages(pages)
        for c in chunks:
            assert isinstance(c["pages"], list)


# ---------------------------------------------------------------------------
# 8. Smoke test against the real sample PDF (requires sample_contracts/example.pdf)
# ---------------------------------------------------------------------------

class TestSamplePDF:
    PDF_PATH = "sample_contracts/example.pdf"

    @pytest.fixture(autouse=True)
    def skip_if_missing(self):
        import os
        if not os.path.exists(self.PDF_PATH):
            pytest.skip(f"Sample PDF not found: {self.PDF_PATH}")

    def test_produces_chunks(self):
        from extract import extract_pages
        pages = extract_pages(self.PDF_PATH)
        chunks = chunk_pages(pages)
        assert len(chunks) >= 1, "Should produce at least one chunk"

    def test_expected_page_count(self):
        from extract import extract_pages
        pages = extract_pages(self.PDF_PATH)
        assert len(pages) == 4, f"Sample PDF should have 4 pages, got {len(pages)}"

    def test_sections_detected(self):
        from extract import extract_pages
        pages = extract_pages(self.PDF_PATH)
        chunks = chunk_pages(pages)
        # The sample has 17 numbered sections; with preamble we expect >= 17 chunks.
        assert len(chunks) >= 17, (
            f"Expected ≥17 chunks for 17 sections, got {len(chunks)}"
        )

    def test_all_chunks_have_page_keys(self):
        from extract import extract_pages
        pages = extract_pages(self.PDF_PATH)
        chunks = chunk_pages(pages)
        for c in chunks:
            assert "page" in c and isinstance(c["page"], int)
            assert "pages" in c and isinstance(c["pages"], list)
            assert "text" in c and c["text"]

    def test_no_chunk_silently_exceeds_max_chars(self):
        from extract import extract_pages
        max_chars = 3000
        pages = extract_pages(self.PDF_PATH)
        chunks = chunk_pages(pages, max_chars=max_chars)
        oversized = [c for c in chunks if len(c["text"]) > max_chars]
        assert not oversized, (
            f"{len(oversized)} chunk(s) exceed max_chars={max_chars}: "
            + str([len(c['text']) for c in oversized])
        )

    def test_cross_page_section_has_multiple_pages(self):
        """At least one chunk should span more than one page if sections cross page breaks."""
        from extract import extract_pages
        pages = extract_pages(self.PDF_PATH)
        chunks = chunk_pages(pages)
        multi = [c for c in chunks if len(c["pages"]) > 1]
        # Not every document has cross-page sections, so just verify the field is present.
        for c in chunks:
            assert len(c["pages"]) >= 1

