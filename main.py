"""ClauseGuard FastAPI Application.

Provides REST API endpoints for automated contract risk analysis.
"""
import asyncio
from collections import defaultdict
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile, status
from pydantic import BaseModel, Field
from fastapi.middleware.cors import CORSMiddleware

from extract import chunk_pages, extract_pages, looks_scanned
from retrieve import retrieve_chunks
from analyze import (
    RETRIEVAL_QUERIES,
    build_fake_findings,
    build_scorecard,
    run_analysis,
)

def parse_cors_origins(origins_env: str | None = None) -> list[str]:
    """Parse comma-separated CORS origins with fallback to local development."""
    if origins_env is None:
        origins_env = os.environ.get("CORS_ORIGINS", "http://localhost:5173")
    origins = [origin.strip() for origin in origins_env.split(",") if origin.strip()]
    return origins or ["http://localhost:5173"]


app = FastAPI(
    title="ClauseGuard API",
    description=(
        "Automated contract risk analysis pipeline using section-aware chunking, "
        "semantic retrieval, and Gemini risk analysis (with offline fake mode for testing)."
    ),
    version="1.0.0",
)

# Configurable CORS origins for deployment
app.add_middleware(
    CORSMiddleware,
    allow_origins=parse_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Rate Limiting & Concurrency Safeguards
# ---------------------------------------------------------------------------

def get_client_ip(request: Request) -> str:
    """Extract client IP, inspecting X-Forwarded-For only when behind a trusted reverse proxy."""
    peer_ip = request.client.host if request.client else "127.0.0.1"

    trusted_proxies_env = os.environ.get("TRUSTED_PROXIES", "")
    trusted_proxies = {p.strip() for p in trusted_proxies_env.split(",") if p.strip()}

    # Only trust X-Forwarded-For if the direct peer is a trusted reverse proxy
    if trusted_proxies and peer_ip in trusted_proxies:
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            # First IP in the list represents the originating client
            client_ip = forwarded_for.split(",")[0].strip()
            if client_ip:
                return client_ip

    return peer_ip


class InMemoryRateLimiter:
    """Sliding-window in-memory per-IP rate limiter."""

    def __init__(self, requests_per_minute: int = 5):
        self.default_limit = requests_per_minute
        self._requests: dict[str, list[float]] = defaultdict(list)
        self._lock = asyncio.Lock()

    async def check(self, client_ip: str, now: float | None = None) -> None:
        """Check if request is permitted. Raises HTTPException(429) if limit exceeded."""
        limit = int(os.environ.get("RATE_LIMIT_PER_MINUTE", str(self.default_limit)))
        if limit <= 0:
            return  # Rate limiting disabled

        if now is None:
            now = time.time()
        window_start = now - 60.0

        async with self._lock:
            timestamps = self._requests[client_ip]
            # Prune timestamps older than 60 seconds
            while timestamps and timestamps[0] <= window_start:
                timestamps.pop(0)

            if len(timestamps) >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please wait a minute before submitting another analysis request.",
                    headers={"Retry-After": "60"},
                )

            timestamps.append(now)

    def reset(self) -> None:
        """Clear all stored rate limit history."""
        self._requests.clear()


rate_limiter = InMemoryRateLimiter(requests_per_minute=5)

# Upload limits and concurrency controls
MAX_UPLOAD_SIZE = 20 * 1024 * 1024  # 20 MiB
MAX_PAGES = 30
CHUNK_SIZE = 1024 * 1024  # 1 MiB chunk reading
MAX_CONCURRENT_ANALYSES = int(os.environ.get("MAX_CONCURRENT_ANALYSES", "2"))
analysis_semaphore = asyncio.Semaphore(MAX_CONCURRENT_ANALYSES)


# ---------------------------------------------------------------------------
# Pydantic Response Models
# ---------------------------------------------------------------------------

class RiskFindingResponse(BaseModel):
    risk: str = Field(..., description="Risk category name (e.g. termination, liability)")
    found: bool = Field(..., description="Whether a risk clause was identified")
    severity: Literal["low", "medium", "high", "none"] = Field(
        ..., description="Assessed risk severity level"
    )
    quote: str = Field(..., description="Exact contract text quoted as evidence")
    page: int = Field(..., description="1-indexed PDF page where the quote appears (0 if not found)")
    explanation: str = Field(..., description="Plain-language explanation of the risk")
    quote_verified: bool = Field(
        ..., description="Whether the quote was verified to exist on the reported page"
    )
    context_chars: int = Field(
        ..., description="Character count of retrieved context evaluated for this risk"
    )


class ScorecardResponse(BaseModel):
    overall_risk: Literal["low", "medium", "high", "no_findings"] = Field(
        ..., description="Highest severity level found among verified risk findings"
    )
    total_risks: int = Field(
        ..., description="Total count of verified risk findings detected"
    )
    findings: list[RiskFindingResponse] = Field(
        ..., description="List of detected risk findings sorted by severity"
    )


class AnalyzeResponse(BaseModel):
    filename: str = Field(..., description="Original name of the uploaded PDF")
    fake_mode: bool = Field(
        ...,
        description=(
            "True if findings were generated using deterministic synthetic test fixtures; "
            "False if analyzed via live Gemini AI."
        ),
    )
    notice: str | None = Field(
        None,
        description=(
            "Explicit advisory notice when results are synthetic test fixtures "
            "rather than real legal risk assessments."
        ),
    )
    scorecard: ScorecardResponse = Field(
        ..., description="Summary scorecard of verified contract risks"
    )
    all_findings: list[RiskFindingResponse] = Field(
        ..., description="All evaluated risk categories and their findings"
    )


# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------

@app.post(
    "/analyze",
    response_model=AnalyzeResponse,
    summary="Analyze a contract PDF for legal risks",
    description=(
        "Upload a PDF contract to extract text, retrieve relevant clauses, "
        "and perform risk analysis. Set `fake_mode=true` to test the full pipeline "
        "with deterministic synthetic fixtures without invoking the Gemini API."
    ),
)
async def analyze_contract(
    request: Request,
    file: UploadFile = File(..., description="The PDF contract to analyze"),
    fake_mode: bool = Query(
        False,
        description=(
            "If true, run in fake mode with deterministic synthetic test fixtures. "
            "Does not invoke Gemini API or consume quota."
        ),
    ),
) -> AnalyzeResponse:
    # 0. Enforce per-IP rate limiting before performing I/O or creating temporary files
    client_ip = get_client_ip(request)
    await rate_limiter.check(client_ip)

    # 1. Validate file extension and MIME type
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Only PDF files (.pdf) are supported. Received: {filename}",
        )

    # 2. Write upload to a secure temporary file with size/magic-bytes validation and guaranteed cleanup
    temp_dir = Path(tempfile.gettempdir())
    temp_file = tempfile.NamedTemporaryFile(
        dir=temp_dir, suffix=".pdf", delete=False
    )
    temp_path = Path(temp_file.name)

    try:
        # Stream contents to temp file, enforcing maximum upload size and valid PDF header
        file_size = 0
        first_chunk = True
        with temp_file:
            while True:
                chunk = file.file.read(CHUNK_SIZE)
                if not chunk:
                    break
                file_size += len(chunk)
                if file_size > MAX_UPLOAD_SIZE:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="File size exceeds the 20MB limit.",
                    )
                if first_chunk:
                    first_chunk = False
                    if not chunk.startswith(b"%PDF-"):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Invalid file content. The uploaded file is not a valid PDF document.",
                        )
                temp_file.write(chunk)

        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Empty file uploaded. Please upload a valid PDF contract.",
            )

        # 3. Extract text from the PDF with safe client error messages (offloaded to thread)
        try:
            pages = await asyncio.to_thread(extract_pages, str(temp_path))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Failed to parse PDF document. The file may be corrupt, password-protected, or malformed.",
            ) from exc

        # 4. Enforce reasonable page limit before expensive chunking/embedding/analysis
        if len(pages) > MAX_PAGES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Document exceeds maximum page limit of {MAX_PAGES} pages. Received: {len(pages)} pages.",
            )

        # 5. Check whether PDF is scanned/image-only
        if looks_scanned(pages):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "This document appears to be a scanned or image-only PDF. "
                    "Only text-based PDFs are supported."
                ),
            )

        # 6. Chunk the extracted pages
        chunks = chunk_pages(pages)

        # 7. Retrieve top-4 chunks per risk query (CPU-intensive ML embeddings offloaded to thread)
        query_to_risk = {q: name for name, q in RETRIEVAL_QUERIES.items()}
        retrieved_by_query = await asyncio.to_thread(
            retrieve_chunks, chunks, list(RETRIEVAL_QUERIES.values()), 4
        )
        retrieved: dict[str, list[dict]] = {
            query_to_risk[query]: hits
            for query, hits in retrieved_by_query.items()
        }

        # 8. Analyze risks: synthetic fake mode vs real Gemini analysis (with concurrency protection)
        if fake_mode:
            findings = build_fake_findings(pages, context_chunks_by_risk=retrieved)
            notice = (
                "[SIMULATED TEST MODE] The findings and scorecard in this response "
                "were generated using deterministic synthetic test fixtures without "
                "calling the Gemini API. They do not constitute genuine legal or "
                "contractual risk assessments."
            )
        else:
            try:
                async with analysis_semaphore:
                    findings = await asyncio.to_thread(
                        run_analysis, pages, context_chunks_by_risk=retrieved
                    )
                notice = None
            except RuntimeError as exc:
                err_msg = str(exc)
                if "API_KEY" in err_msg or "environment variable" in err_msg:
                    client_detail = "Contract analysis service is temporarily unavailable. Please try again later."
                else:
                    client_detail = err_msg
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=client_detail,
                ) from exc

        # 9. Build scorecard
        scorecard_dict = build_scorecard(findings)

        return AnalyzeResponse(
            filename=filename,
            fake_mode=fake_mode,
            notice=notice,
            scorecard=ScorecardResponse(
                overall_risk=scorecard_dict["overall_risk"],
                total_risks=scorecard_dict["total_risks"],
                findings=[RiskFindingResponse(**f) for f in scorecard_dict["findings"]],
            ),
            all_findings=[RiskFindingResponse(**f) for f in findings],
        )

    finally:
        # Guarantee removal of temporary file
        if temp_path.exists():
            try:
                os.unlink(temp_path)
            except OSError:
                pass

