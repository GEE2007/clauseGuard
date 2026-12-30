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
    """Reads bytes from the synthetic test fixture contract PDF."""
    pdf_path = Path("tests/fixtures/synthetic_contract.pdf")
    assert pdf_path.exists(), "tests/fixtures/synthetic_contract.pdf must exist for tests"
    return pdf_path.read_bytes()


@pytest.fixture(autouse=True)
def reset_rate_limiter_state():
    """Ensure in-memory rate limiter is reset before and after every test."""
    main.rate_limiter.reset()
    yield
    main.rate_limiter.reset()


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


# ---------------------------------------------------------------------------
# 10. Pre-deployment Hardening & Upload Validation Tests
# ---------------------------------------------------------------------------

def test_reject_incorrect_content_with_pdf_extension(client):
    """Reject non-PDF file content even when filename ends with .pdf."""
    fake_content = b"This is plain text pretending to be a PDF file."
    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("fake.pdf", fake_content, "application/pdf")},
    )
    assert response.status_code == 400
    assert "Invalid file content. The uploaded file is not a valid PDF document." in response.json()["detail"]


def test_reject_oversized_pdf_upload(client):
    """Reject uploads larger than 20 MiB with HTTP 413."""
    # Create bytes slightly exceeding 20 MiB starting with valid PDF header
    oversized_bytes = b"%PDF-1.4 " + b"0" * (20 * 1024 * 1024 + 100)
    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("oversized.pdf", oversized_bytes, "application/pdf")},
    )
    assert response.status_code == 413
    assert "File size exceeds the 20MB limit." in response.json()["detail"]


def test_reject_page_limit_violation(client):
    """Reject PDFs with more than 30 pages with HTTP 400."""
    import io
    import pypdfium2 as pdfium

    # Generate a lightweight 35-page PDF in memory
    pdf = pdfium.PdfDocument.new()
    for _ in range(35):
        pdf.new_page(width=595, height=842)
    buf = io.BytesIO()
    pdf.save(buf)
    pdf_bytes = buf.getvalue()

    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("long_document.pdf", pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 400
    assert "Document exceeds maximum page limit of 30 pages" in response.json()["detail"]
    assert "35 pages" in response.json()["detail"]


def test_accept_valid_pdf_under_limits(client, sample_pdf_bytes):
    """Verify that a valid PDF conforming to size and page limits succeeds."""
    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("valid_contract.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["filename"] == "valid_contract.pdf"
    assert len(data["all_findings"]) == 4


def test_temp_file_cleanup_on_413_oversized(client, monkeypatch):
    """Verify temp file is deleted when upload is rejected with HTTP 413."""
    created_temp_paths = []
    real_named_temp_file = main.tempfile.NamedTemporaryFile

    def tracking_temp_file(*args, **kwargs):
        tf = real_named_temp_file(*args, **kwargs)
        created_temp_paths.append(Path(tf.name))
        return tf

    monkeypatch.setattr(main.tempfile, "NamedTemporaryFile", tracking_temp_file)

    oversized_bytes = b"%PDF-1.4 " + b"0" * (20 * 1024 * 1024 + 100)
    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("oversized.pdf", oversized_bytes, "application/pdf")},
    )
    assert response.status_code == 413
    assert len(created_temp_paths) == 1
    assert not created_temp_paths[0].exists(), "Temporary file was not cleaned up after HTTP 413!"


def test_temp_file_cleanup_on_invalid_content(client, monkeypatch):
    """Verify temp file is deleted when upload has invalid magic bytes."""
    created_temp_paths = []
    real_named_temp_file = main.tempfile.NamedTemporaryFile

    def tracking_temp_file(*args, **kwargs):
        tf = real_named_temp_file(*args, **kwargs)
        created_temp_paths.append(Path(tf.name))
        return tf

    monkeypatch.setattr(main.tempfile, "NamedTemporaryFile", tracking_temp_file)

    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("invalid.pdf", b"Not a PDF header", "application/pdf")},
    )
    assert response.status_code == 400
    assert len(created_temp_paths) == 1
    assert not created_temp_paths[0].exists(), "Temporary file was not cleaned up after 400!"


def test_enable_cache_toggle(monkeypatch, tmp_path):
    """Verify that ENABLE_CACHE=false prevents reading from and writing to disk cache."""
    finding = analyze.RiskFinding(
        found=True,
        severity="low",
        quote="Test quote",
        page=1,
        explanation="Test explanation",
    )
    cache_file = tmp_path / "test_cache.json"

    # Default / ENABLE_CACHE=true: saving writes to disk
    monkeypatch.setenv("ENABLE_CACHE", "true")
    analyze.save_cached_finding(cache_file, finding)
    assert cache_file.exists()
    loaded = analyze.load_cached_finding(cache_file)
    assert loaded == finding

    # ENABLE_CACHE=false: saving does not write, loading returns None
    cache_file_2 = tmp_path / "disabled_cache.json"
    monkeypatch.setenv("ENABLE_CACHE", "false")
    analyze.save_cached_finding(cache_file_2, finding)
    assert not cache_file_2.exists()
    assert analyze.load_cached_finding(cache_file) is None


def test_internal_error_sanitization(client, sample_pdf_bytes, monkeypatch):
    """Verify that internal error details containing API keys or env vars are shielded."""
    def exploding_analysis(*args, **kwargs):
        raise RuntimeError("GEMINI_API_KEY environment variable is not set. Internal server details.")

    monkeypatch.setattr(main, "run_analysis", exploding_analysis)

    response = client.post(
        "/analyze?fake_mode=false",
        files={"file": ("example.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 503
    detail = response.json()["detail"]
    assert "API_KEY" not in detail
    assert "Contract analysis service is temporarily unavailable" in detail


# ---------------------------------------------------------------------------
# 11. Rate Limiting, Proxy Handling, and CORS Origins Tests
# ---------------------------------------------------------------------------

def test_rate_limit_exceeded_returns_429(client, sample_pdf_bytes, monkeypatch):
    """Assert HTTP 429 and generic message when request count exceeds limit."""
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "5")

    # Send 5 requests within limit
    for i in range(5):
        resp = client.post(
            "/analyze?fake_mode=true",
            files={"file": (f"doc_{i}.pdf", sample_pdf_bytes, "application/pdf")},
        )
        assert resp.status_code == 200

    # 6th request exceeds limit
    exceeded_resp = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("doc_exceeded.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert exceeded_resp.status_code == 429
    assert "Rate limit exceeded. Please wait a minute" in exceeded_resp.json()["detail"]
    assert exceeded_resp.headers.get("retry-after") == "60"


def test_rate_limit_independent_per_ip(client, sample_pdf_bytes, monkeypatch):
    """Verify that hitting the rate limit on IP A does not block requests from IP B."""
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "2")
    # Trust testclient as proxy so X-Forwarded-For is respected
    monkeypatch.setenv("TRUSTED_PROXIES", "testclient")

    # Send 2 requests from IP A
    for _ in range(2):
        resp = client.post(
            "/analyze?fake_mode=true",
            headers={"X-Forwarded-For": "198.51.100.1"},
            files={"file": ("doc.pdf", sample_pdf_bytes, "application/pdf")},
        )
        assert resp.status_code == 200

    # 3rd request from IP A is rate limited
    resp_a_blocked = client.post(
        "/analyze?fake_mode=true",
        headers={"X-Forwarded-For": "198.51.100.1"},
        files={"file": ("doc.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert resp_a_blocked.status_code == 429

    # Request from IP B succeeds
    resp_b = client.post(
        "/analyze?fake_mode=true",
        headers={"X-Forwarded-For": "198.51.100.2"},
        files={"file": ("doc.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert resp_b.status_code == 200


def test_untrusted_proxy_ignores_x_forwarded_for(client, sample_pdf_bytes, monkeypatch):
    """Verify that arbitrary X-Forwarded-For headers are ignored when peer is untrusted."""
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "2")
    # Ensure TRUSTED_PROXIES is empty
    monkeypatch.setenv("TRUSTED_PROXIES", "")

    # Both requests send different X-Forwarded-For, but both come from 'testclient'
    resp1 = client.post(
        "/analyze?fake_mode=true",
        headers={"X-Forwarded-For": "1.1.1.1"},
        files={"file": ("doc1.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert resp1.status_code == 200

    resp2 = client.post(
        "/analyze?fake_mode=true",
        headers={"X-Forwarded-For": "2.2.2.2"},
        files={"file": ("doc2.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert resp2.status_code == 200

    # 3rd request from testclient is blocked despite spoofed X-Forwarded-For header
    resp3 = client.post(
        "/analyze?fake_mode=true",
        headers={"X-Forwarded-For": "3.3.3.3"},
        files={"file": ("doc3.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert resp3.status_code == 429


def test_cors_origins_parsing():
    """Verify CORS_ORIGINS parser handles single, multiple, and whitespace-padded origins."""
    assert main.parse_cors_origins(None) == ["http://localhost:5173"]
    assert main.parse_cors_origins("") == ["http://localhost:5173"]
    assert main.parse_cors_origins("https://example.com") == ["https://example.com"]
    assert main.parse_cors_origins(" https://app.example.com , https://demo.example.com ") == [
        "https://app.example.com",
        "https://demo.example.com",
    ]
    assert main.parse_cors_origins("https://app.example.com, ,") == ["https://app.example.com"]


def test_safe_handling_of_malformed_pdf_no_traceback(client):
    """Verify malformed PDF produces a sanitized HTTP 422 with no server stack traces."""
    corrupted_pdf = b"%PDF-1.4\n%corrupt trailer without xref table or root catalog"
    response = client.post(
        "/analyze?fake_mode=true",
        files={"file": ("corrupt.pdf", corrupted_pdf, "application/pdf")},
    )
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail == "Failed to parse PDF document. The file may be corrupt, password-protected, or malformed."
    # Ensure internal python module paths or traceback keywords are not leaked
    assert "Traceback" not in detail
    assert "pdfminer" not in detail
    assert "File \"" not in detail


def test_async_analysis_offloaded_to_thread(client, sample_pdf_bytes, monkeypatch):
    """Verify that run_analysis is executed off the event loop in a worker thread."""
    import threading
    caller_thread_id = threading.get_ident()
    execution_thread_ids = []

    def tracking_analysis(pages, context_chunks_by_risk=None):
        execution_thread_ids.append(threading.get_ident())
        return analyze.build_fake_findings(pages, context_chunks_by_risk=context_chunks_by_risk)

    monkeypatch.setattr(main, "run_analysis", tracking_analysis)

    response = client.post(
        "/analyze?fake_mode=false",
        files={"file": ("example.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 200
    assert len(execution_thread_ids) == 1
    # In asyncio.to_thread, the execution thread ID must differ from the calling event loop thread
    assert execution_thread_ids[0] != caller_thread_id


# ---------------------------------------------------------------------------
# 12. Embedding Model Singleton & Concurrency Tests
# ---------------------------------------------------------------------------

def test_embedding_model_singleton_reuses_instance(monkeypatch):
    """Verify that get_embedding_model reuses a single cached model across repeated calls."""
    import retrieve

    init_count = 0

    class MockTextEmbedding:
        def __init__(self, model_name):
            nonlocal init_count
            init_count += 1
            self.model_name = model_name

    saved_model = retrieve._embedding_model
    retrieve._embedding_model = None
    try:
        monkeypatch.setattr(retrieve, "TextEmbedding", MockTextEmbedding)

        m1 = retrieve.get_embedding_model()
        m2 = retrieve.get_embedding_model()
        m3 = retrieve.get_embedding_model()

        assert init_count == 1
        assert m1 is m2
        assert m2 is m3
        assert m1.model_name == "sentence-transformers/all-MiniLM-L6-v2"
    finally:
        retrieve._embedding_model = saved_model


def test_embedding_model_concurrent_initialization(monkeypatch):
    """Verify that concurrent calls to get_embedding_model from multiple threads create exactly one instance."""
    import concurrent.futures
    import threading
    import time
    import retrieve

    init_counter = 0
    counter_lock = threading.Lock()

    class DelayedMockTextEmbedding:
        def __init__(self, model_name):
            nonlocal init_counter
            time.sleep(0.01)  # Simulate initialization delay to expose race conditions
            with counter_lock:
                init_counter += 1
            self.model_name = model_name

    saved_model = retrieve._embedding_model
    retrieve._embedding_model = None
    try:
        monkeypatch.setattr(retrieve, "TextEmbedding", DelayedMockTextEmbedding)

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(retrieve.get_embedding_model) for _ in range(10)]
            results = [f.result() for f in futures]

        assert init_counter == 1
        assert len(set(id(r) for r in results)) == 1
    finally:
        retrieve._embedding_model = saved_model


def test_retrieve_chunks_reuses_cached_model(monkeypatch):
    """Verify that retrieve_chunks reuses the cached singleton across separate calls."""
    import numpy as np
    import retrieve

    call_count = 0

    class MockEmbeddingModel:
        def __init__(self, model_name):
            nonlocal call_count
            call_count += 1
            self.model_name = model_name

        def embed(self, texts, batch_size=8):
            # Generator yielding 1D NumPy arrays with 384 dimensions per input text
            for _ in texts:
                yield np.ones(384, dtype="float32")

    saved_model = retrieve._embedding_model
    retrieve._embedding_model = None
    try:
        monkeypatch.setattr(retrieve, "TextEmbedding", MockEmbeddingModel)

        chunks_a = [{"text": "First clause text", "page": 1, "pages": [1]}]
        chunks_b = [{"text": "Second clause text", "page": 2, "pages": [2]}]

        res_a = retrieve.retrieve_chunks(chunks_a, ["Query 1"])
        res_b = retrieve.retrieve_chunks(chunks_b, ["Query 2"])

        assert call_count == 1
        assert "Query 1" in res_a
        assert "Query 2" in res_b
        assert len(res_a["Query 1"]) == 1
        assert len(res_b["Query 2"]) == 1
    finally:
        retrieve._embedding_model = saved_model


def test_generate_with_retries_reraises_after_four_server_errors(monkeypatch):
    from google.genai import errors

    calls = []

    class FakeModels:
        def generate_content(self, **kwargs):
            calls.append(kwargs["model"])
            raise errors.ServerError(
                503,
                {"error": {"message": "Simulated service unavailable"}},
            )

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(analyze, "get_client", lambda: FakeClient())
    monkeypatch.setattr(analyze.time, "sleep", lambda seconds: None)

    try:
        analyze.generate_with_retries(analyze.MODEL, "test prompt")
        assert False, "Expected ServerError to be raised"
    except errors.ServerError:
        pass

    assert calls == [analyze.MODEL] * 4


def test_check_risk_uses_fallback_after_primary_retries_fail(monkeypatch, tmp_path):
    from google.genai import errors

    calls = []

    class FakeModels:
        def generate_content(self, **kwargs):
            calls.append(kwargs["model"])

            if kwargs["model"] == analyze.MODEL:
                raise errors.ServerError(
                    503,
                    {"error": {"message": "Simulated service unavailable"}},
                )

            return type(
                "FakeResponse",
                (),
                {"parsed": analyze.RiskFinding(
                    found=False,
                    severity="none",
                    quote="",
                    page=1,
                    explanation="No risk found.",
                )},
            )()

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(analyze, "get_client", lambda: FakeClient())
    monkeypatch.setattr(analyze.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(analyze, "CACHE_DIR", tmp_path)

    result = analyze.check_risk(
    pages=[{"page": 1, "text": "This is a test contract clause."}],
    risk_name="termination",
    description="Check for termination-related risks.",
    )

    assert calls.count(analyze.MODEL) == 4
    assert calls.count(analyze.FALLBACK_MODEL) == 1
    assert result.severity == "none"

