"""ClauseGuard FastAPI Application.

Provides REST API endpoints for automated contract risk analysis.
"""
import os
import shutil
import tempfile
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Query, UploadFile, status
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

app = FastAPI(
    title="ClauseGuard API",
    description=(
        "Automated contract risk analysis pipeline using section-aware chunking, "
        "semantic retrieval, and Gemini risk analysis (with offline fake mode for testing)."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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
    file: UploadFile = File(..., description="The PDF contract to analyze"),
    fake_mode: bool = Query(
        False,
        description=(
            "If true, run in fake mode with deterministic synthetic test fixtures. "
            "Does not invoke Gemini API or consume quota."
        ),
    ),
) -> AnalyzeResponse:
    # 1. Validate file extension and MIME type
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Only PDF files (.pdf) are supported. Received: {filename}",
        )

    # 2. Write upload to a secure temporary file with guaranteed cleanup
    temp_dir = Path(tempfile.gettempdir())
    temp_file = tempfile.NamedTemporaryFile(
        dir=temp_dir, suffix=".pdf", delete=False
    )
    temp_path = Path(temp_file.name)

    try:
        # Stream contents to temp file and enforce minimum size (non-empty)
        file_size = 0
        with temp_file:
            shutil.copyfileobj(file.file, temp_file)
            file_size = temp_file.tell()

        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Empty file uploaded. Please upload a valid PDF contract.",
            )

        # 3. Extract text from the PDF
        try:
            pages = extract_pages(str(temp_path))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Failed to parse PDF document: {exc}",
            ) from exc

        # 4. Check whether PDF is scanned/image-only
        if looks_scanned(pages):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "This document appears to be a scanned or image-only PDF. "
                    "Only text-based PDFs are supported."
                ),
            )

        # 5. Chunk the extracted pages
        chunks = chunk_pages(pages)

        # 6. Retrieve top-4 chunks per risk query
        query_to_risk = {q: name for name, q in RETRIEVAL_QUERIES.items()}
        retrieved_by_query = retrieve_chunks(
            chunks, list(RETRIEVAL_QUERIES.values()), top_k=4
        )
        retrieved: dict[str, list[dict]] = {
            query_to_risk[query]: hits
            for query, hits in retrieved_by_query.items()
        }

        # 7. Analyze risks: synthetic fake mode vs real Gemini analysis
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
                findings = run_analysis(pages, context_chunks_by_risk=retrieved)
                notice = None
            except RuntimeError as exc:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=str(exc),
                ) from exc

        # 8. Build scorecard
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

