"""Pytest suite for the ClauseGuard FastAPI application (main.py).

Verifies endpoint behavior, validation, error handling, temporary file cleanup,
schema conformance, and guarantees zero Gemini API requests during fake mode.
"""
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

import main
from main import app, AnalyzeResponse
import analyze


@pytest.fixture
def client():
    """Provides a TestClient for the FastAPI app."""
    return TestClient(app)


@pytest.fixture
def sample_pdf_bytes():
    """Reads bytes from the project's sample contract PDF."""
    pdf_path = Path("sample_contracts/example.pdf")
    assert pdf_path.exists(), "sample_contracts/example.pdf must exist for tests"
    return pdf_path.read_bytes()


# ---------------------------------------------------------------------------
# 1. Fake-mode success & AnalyzeResponse validation
# ---------------------------------------------------------------------------

def test_fake_mode_success(client, sample_pdf_bytes):
    """Assert HTTP 200, fake_mode=True, notice, 4 risks, and valid schema."""
    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("example.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 200
    data = response.json()

    # Validate against Pydantic model
    validated = AnalyzeResponse(**data)
    assert validated.fake_mode is True
    assert validated.filename == "example.pdf"
    assert validated.notice is not None
    assert "[SIMULATED TEST MODE]" in validated.notice

    # Check risk categories
    returned_risks = {f.risk for f in validated.all_findings}
    expected_risks = {"termination", "liability", "auto_renewal", "payment_terms"}
    assert returned_risks == expected_risks

    # Scorecard assertions
    assert validated.scorecard.overall_risk in {"low", "medium", "high", "no_findings"}
    assert validated.scorecard.total_risks == len(validated.scorecard.findings)


# ---------------------------------------------------------------------------
# 2. Strict guarantee: No Gemini calls in fake mode
# ---------------------------------------------------------------------------

def test_no_gemini_calls_in_fake_mode(client, sample_pdf_bytes, monkeypatch):
    """Monkeypatch client & generation functions to assert zero Gemini calls."""
    def forbidden_client(*args, **kwargs):
        raise AssertionError("analyze.get_client() was called in fake mode!")

    def forbidden_generate(*args, **kwargs):
        raise AssertionError("analyze.generate_with_retries() was called in fake mode!")

    monkeypatch.setattr(analyze, "get_client", forbidden_client)
    monkeypatch.setattr(analyze, "generate_with_retries", forbidden_generate)

    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("example.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 200
    assert response.json()["fake_mode"] is True


# ---------------------------------------------------------------------------
# 3. Reject non-PDF uploads
# ---------------------------------------------------------------------------

def test_reject_non_pdf_upload(client):
    """Reject files with non-.pdf extensions with HTTP 400."""
    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("notes.txt", b"Contract notes here", "text/plain")},
    )
    assert response.status_code == 400
    assert "Only PDF files (.pdf) are supported" in response.json()["detail"]


# ---------------------------------------------------------------------------
# 4. Reject empty PDF uploads
# ---------------------------------------------------------------------------

def test_reject_empty_pdf_upload(client):
    """Reject 0-byte PDF files with HTTP 400."""
    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert response.status_code == 400
    assert "Empty file uploaded" in response.json()["detail"]


# ---------------------------------------------------------------------------
# 5. Reject malformed PDF
# ---------------------------------------------------------------------------

def test_reject_malformed_pdf_upload(client):
    """Reject corrupt/non-empty non-PDF bytes with HTTP 422."""
    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("corrupt.pdf", b"%PDF-1.4 header but corrupt content", "application/pdf")},
    )
    assert response.status_code == 422
    assert "Failed to parse PDF document" in response.json()["detail"]


# ---------------------------------------------------------------------------
# 6. Scanned/image-only PDF handling
# ---------------------------------------------------------------------------

def test_reject_scanned_pdf(client, sample_pdf_bytes, monkeypatch):
    """Reject scanned PDFs identified by looks_scanned() with HTTP 422."""
    # Patch looks_scanned where main.py imports and uses it
    monkeypatch.setattr(main, "looks_scanned", lambda pages: True)

    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("scanned.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 422
    assert "scanned or image-only pdf" in response.json()["detail"].lower()


# ---------------------------------------------------------------------------
# 7. Temporary file cleanup (success and error paths)
# ---------------------------------------------------------------------------

def test_temp_file_cleanup_on_success(client, sample_pdf_bytes, monkeypatch):
    """Verify temp file is deleted after successful processing."""
    created_temp_paths = []
    real_named_temp_file = main.tempfile.NamedTemporaryFile

    def tracking_temp_file(*args, **kwargs):
        tf = real_named_temp_file(*args, **kwargs)
        created_temp_paths.append(Path(tf.name))
        return tf

    monkeypatch.setattr(main.tempfile, "NamedTemporaryFile", tracking_temp_file)

    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("example.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 200
    assert len(created_temp_paths) == 1
    assert not created_temp_paths[0].exists(), "Temporary file was not cleaned up after success!"


def test_temp_file_cleanup_on_failure(client, sample_pdf_bytes, monkeypatch):
    """Verify temp file is deleted even when an unhandled exception occurs in processing."""
    created_temp_paths = []
    real_named_temp_file = main.tempfile.NamedTemporaryFile

    def tracking_temp_file(*args, **kwargs):
        tf = real_named_temp_file(*args, **kwargs)
        created_temp_paths.append(Path(tf.name))
        return tf

    monkeypatch.setattr(main.tempfile, "NamedTemporaryFile", tracking_temp_file)

    # Force an error during chunk_pages
    def exploding_chunk_pages(pages):
        raise RuntimeError("Simulated processing crash")

    monkeypatch.setattr(main, "chunk_pages", exploding_chunk_pages)

    with pytest.raises(RuntimeError, match="Simulated processing crash"):
        client.post(
            "/analyze?fake_mode=true",
            files={"file": ("example.pdf", sample_pdf_bytes, "application/pdf")},
        )

    assert len(created_temp_paths) == 1
    assert not created_temp_paths[0].exists(), "Temporary file was not cleaned up after error!"


# ---------------------------------------------------------------------------
# 8. Response schema field and type validation
# ---------------------------------------------------------------------------

def test_response_schema_fields(client, sample_pdf_bytes):
    """Verify detailed structure of findings and scorecard fields."""
    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("example.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 200
    data = response.json()

    # Top-level fields
    assert isinstance(data["filename"], str)
    assert isinstance(data["fake_mode"], bool)
    assert isinstance(data["notice"], str)
    assert isinstance(data["scorecard"], dict)
    assert isinstance(data["all_findings"], list)

    # Scorecard fields
    scorecard = data["scorecard"]
    assert "overall_risk" in scorecard
    assert "total_risks" in scorecard
    assert isinstance(scorecard["findings"], list)

    # Finding items fields and types
    for item in data["all_findings"]:
        assert isinstance(item["risk"], str)
        assert isinstance(item["found"], bool)
        assert item["severity"] in {"low", "medium", "high", "none"}
        assert isinstance(item["quote"], str)
        assert isinstance(item["page"], int)
        assert isinstance(item["explanation"], str)
        assert isinstance(item["quote_verified"], bool)
        assert isinstance(item["context_chars"], int)


# ---------------------------------------------------------------------------
# 9. OpenAPI documentation endpoints
# ---------------------------------------------------------------------------

def test_docs_and_openapi_endpoints(client):
    """Verify /docs and /openapi.json are accessible and valid."""
    docs_resp = client.get("/docs")
    assert docs_resp.status_code == 200

    openapi_resp = client.get("/openapi.json")
    assert openapi_resp.status_code == 200
    schema = openapi_resp.json()
    assert schema["info"]["title"] == "ClauseGuard API"
    assert "/analyze" in schema["paths"]
    assert "post" in schema["paths"]["/analyze"]

def test_primary_model_failure_uses_fallback(monkeypatch, tmp_path):
    from google.genai import errors

    calls = []

    # Verbatim clause from sample_contracts/Sample Contract_ On-line publication (2) _ Kernochan.pdf (Page 1)
    clause_text = (
        "Payment shall be due within 14 days upon publication of the article "
        "so long as this contract is signed and received by [Publication] prior to publication."
    )

    finding = analyze.RiskFinding(
        found=True,
        severity="medium",
        quote=clause_text,
        page=1,
        explanation="Payment is conditioned upon publication of the article.",
    )

    class FakeResponse:
        parsed = finding

    def fake_generate(model, prompt):
        calls.append(model)
        if model == analyze.MODEL:
            raise errors.ServerError(
                500,
                {"error": {"message": "Simulated server failure"}},
            )
        return FakeResponse()

    monkeypatch.setattr(analyze, "generate_with_retries", fake_generate)
    monkeypatch.setattr(analyze, "get_cache_path", lambda prompt: tmp_path / "test.json")
    monkeypatch.setattr(analyze, "load_cached_finding", lambda path: None)
    monkeypatch.setattr(analyze, "save_cached_finding", lambda path, finding: None)

    pages = [{"page": 1, "text": clause_text}]
    result = analyze.check_risk(
        pages=pages,
        risk_name="payment_terms",
        description="Check payment terms.",
    )

    assert calls == [analyze.MODEL, analyze.FALLBACK_MODEL]
    assert result == finding


def test_primary_model_429_raises_quota_error_without_fallback(monkeypatch, tmp_path):
    from google.genai import errors

    calls = []

    # Verbatim clause from sample_contracts/Sample Contract_ On-line publication (2) _ Kernochan.pdf (Page 1)
    clause_text = (
        "Payment shall be due within 14 days upon publication of the article "
        "so long as this contract is signed and received by [Publication] prior to publication."
    )

    def fake_generate(model, prompt):
        calls.append(model)
        raise errors.ClientError(
            429,
            {"error": {"message": "Resource exhausted", "code": 429, "status": "RESOURCE_EXHAUSTED"}},
        )

    monkeypatch.setattr(analyze, "generate_with_retries", fake_generate)
    monkeypatch.setattr(analyze, "get_cache_path", lambda prompt: tmp_path / "test.json")
    monkeypatch.setattr(analyze, "load_cached_finding", lambda path: None)
    monkeypatch.setattr(analyze, "save_cached_finding", lambda path, finding: None)

    pages = [{"page": 1, "text": clause_text}]
    with pytest.raises(RuntimeError, match=r"Gemini API quota exhausted \(HTTP 429\)"):
        analyze.check_risk(
            pages=pages,
            risk_name="payment_terms",
            description="Check payment terms.",
        )

    assert calls == [analyze.MODEL]
