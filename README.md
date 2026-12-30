# ClauseGuard

ClauseGuard is an AI-assisted contract risk reviewer. Upload a text-based PDF contract and it checks four risk areas — termination, liability, auto-renewal, and payment terms — then returns a scorecard with the exact quote, page number, severity, and a plain-language explanation for each finding.

> **Not legal advice:** ClauseGuard is a learning/demo project. It does not replace review by a qualified lawyer.

> **Privacy:** Contract sections analyzed by the application are sent to Google's Gemini API. Do not upload confidential or personally identifiable contracts to the demo deployment.

**Live Demo:** [ClauseGuard](https://clause-guard-six.vercel.app/)

**API Documentation:** [FastAPI Docs](https://clauseguard-api-rtbn.onrender.com/docs)

## How It Works

```text
PDF upload
  └── Extract text per page (pdfplumber)
      └── Split into section/heading-based chunks (max 3,000 characters, zero overlap)
          └── Embed chunks (FastEmbed, all-MiniLM-L6-v2, ONNX Runtime) and index (FAISS)
              └── Retrieve top 4 chunks for each risk category (cosine similarity via IndexFlatIP)
                  └── Gemini analyzes each risk using retrieved chunks
                      └── Deterministic quote verification (Python whitespace normalization)
                          └── Return a scorecard with verified findings
```

## Design Decisions

- **Two-Stage RAG Pipeline:** Analyzing commercial contracts with full-document prompts increases token latency, cost, and dilution of relevant clauses. ClauseGuard decouples analysis into two distinct stages:
  1. **Stage 1 (Retrieval):** Slices text into section-bounded chunks (max 3,000 characters, zero overlap), embeds them with FastEmbed (`all-MiniLM-L6-v2` via ONNX Runtime), and queries an ephemeral in-memory FAISS `IndexFlatIP` index using targeted legal queries to fetch the top 4 candidate chunks per risk category.
  2. **Stage 2 (Classification):** Passes only the top 4 candidate chunks to Google Gemini with a strict Pydantic `RiskFinding` response schema.
- **Deterministic Quote Verification:** Quote verification uses a deterministic Python whitespace-normalized substring check rather than an expensive or non-deterministic LLM self-correction loop. The model must quote the contract verbatim. The backend validates the quote against the reported page first, searches other pages if misattributed, corrects the page number when found elsewhere, and excludes unverified findings from the risk scorecard.
- **In-Memory Vector Indexing:** Contracts are not retained in an external or cloud vector database; FAISS embeddings are held in memory per request and discarded after retrieval. However, the application defaults to `ENABLE_CACHE=true`, which can persist extracted findings and contract quotes to the server's local disk cache. In the live Render demo deployment, caching is explicitly disabled (`ENABLE_CACHE=false`), but self-hosted deployments must ensure caching is turned off if handling sensitive or confidential documents.
- **Deterministic Simulated Mode:** `fake_mode=true` runs the pipeline with deterministic synthetic findings and zero Gemini calls, enabling end-to-end integration and UI testing without API dependencies or quota usage.
- **Defense-in-Depth Safeguards:** Enforces a 20 MiB upload limit (streamed in 1 MiB chunks to validate headers before full buffering), `%PDF-` file signature checks, a 30-page ceiling, scanned-PDF detection (< 200 characters), per-IP rate limiting (5 req/min), and a concurrency cap (default 2, configured via `MAX_CONCURRENT_ANALYSES`) to safeguard container memory.

## Tech Stack

| Layer       | Technology                                                                                           |
| ----------- | ---------------------------------------------------------------------------------------------------- |
| Frontend    | React 19, Vite, React Router; deployed on Vercel                                                     |
| Backend     | FastAPI, Uvicorn; deployed on Render                                                                 |
| PDF parsing | pdfplumber                                                                                           |
| Retrieval   | FastEmbed (all-MiniLM-L6-v2, ONNX Runtime) + FAISS (`IndexFlatIP` with L2-normalized vectors for exact cosine similarity) |
| LLM         | Google Gemini (`gemini-3.5-flash-lite` primary, `gemini-3.8-flash` fallback) via the `google-genai` SDK |

## Evaluation & Benchmark Results

The pipeline was evaluated against a benchmark of 5 commercial and public-sector contract PDFs comprising 20 labeled contract-category pairs (10 positive risk cases, 10 negative cases) under a written labeling rubric (`ground_truth_rubric.md`). Ground-truth labels were created by one person and were not independently reviewed. The liability query was changed after labelling, so these are not clean held-out results.

### Stage 1: Retrieval Performance (FastEmbed + FAISS)

Stage 1 evaluates whether **at least one** labelled adverse risk clause (not necessarily all labelled clauses for a row) was captured in the top 4 retrieved chunks (`top_k=4`) with zero Gemini API calls.

| Metric | Result | Evaluation Context |
| :--- | :---: | :--- |
| **Top-4 Retrieval Hit Rate (Manual Review)** | **90.0% (9 / 10)** | Manually verified under the "at least one labelled clause" rule across all 10 positive cases. If the GOV.UK `liability` row instead requires the Supplier uncapped indemnity clauses (`14.5` at rank #10 / `10.5` at rank #23) rather than `14.4` (rank #1), the score is **8/10 (80.0%)**. |
| **Automated Heuristic Script Score** | **80.0% (8 / 10)** | After correcting the GOV.UK labels to exact PDF text, the evaluation script's 8-word shingle matcher flagged 1 hit (`Freelance Writer / payment_terms`) as a miss because its ground-truth excerpt was paraphrased; manual inspection confirmed it is in the single-chunk document at rank #1. |
| **Multi-Chunk Document Hit Rate** | **87.5% (7 / 8)** | Short contracts (under 3,000 characters, such as the one-page Freelance Writer sample) become a single chunk, so top-4 retrieval is trivially a hit. Across multi-chunk contracts requiring semantic filtering, the top-4 retrieval hit rate was 7/8. |
| **SentenceTransformers Baseline Parity** | **90.0% (9 / 10)** | Matches the historical SentenceTransformers 9/10 hit rate on the identical evaluation set. |

- **Analysis of the Single Retrieval Miss:** In `General Terms v1.0 (HTML) - GOV.UK.pdf` (yielding 244 chunks, evaluated offline without the application's 30-page upload cap), the Buyer's payment set-off clause (**Clause 4.9**, page 8) ranked **#5** (FastEmbed cosine similarity 0.4269; historical SentenceTransformers similarity 0.4190). Standalone micro-chunks (`"4. Pricing and payments"`) on page 1 (Table of Contents) and page 7 (section heading) scored 0.4365, occupying ranks #3 and #4 and narrowly pushing Clause 4.9 out of the top 4. *(Note: This ground-truth label was corrected after the evaluation from misnumbered Clauses 4.11 & 4.12 with cross-contract wording to the exact PDF text of Clauses 4.9 & 4.11.)* (Additionally, in the liability query for this document, two of the four retrieved slots were occupied by short fragments of 66 and 141 characters).

### Stage 2: Risk Classification Performance (`gemini-3.8-flash`)

Stage 2 evaluates whether Gemini correctly classified adverse risks and extracted verifiable quotes when evaluating the top-4 retrieved chunks.

| Metric | Score | Formula / Definition |
| :--- | :---: | :--- |
| **Accuracy** | **85.0%** | (TP + TN) / Total = (9 + 8) / 20 |
| **Precision** | **81.8%** | TP / (TP + FP) = 9 / (9 + 2) |
| **Recall** | **90.0%** | TP / (TP + FN) = 9 / (9 + 1) |
| **F1-Score** | **85.7%** | 2 · (Precision · Recall) / (Precision + Recall) |

#### Confusion Matrix (20 Contract-Category Pairs)

| | Predicted Positive | Predicted Negative |
| :--- | :---: | :---: |
| **Actual Positive (10)** | **TP = 9** | **FN = 1** |
| **Actual Negative (10)** | **FP = 2** | **TN = 8** |

- **False Negative (1 case):** In `General Terms v1.0 (HTML) - GOV.UK.pdf`, the rank-1 retrieved chunk (similarity 0.6287, page 23) contained Clause `14.4`, listing the Management Charge / Default Management Charge obligation (`14.4.4`) among mutual carve-outs alongside death, personal injury, bribery, fraud, and non-excludable liability. **Gemini never received the Supplier-only uncapped indemnity clause (`14.5`, rank #10) or the IPR Claim indemnity (`10.5`, rank #23).** Gemini returned "no risk detected" — so either the model treated `14.4` as standard carve-outs (making the `14.4` label debatable), or the stronger uncapped-indemnity risk (`14.5` / `10.5`) was a retrieval miss that never reached the model.
- **False Positives (2 cases):** Gemini flagged termination risks in two agreements where no unilateral risk existed:
  - *Digital publication agreement (`Sample Contract_ On-line publication (2) _ Kernochan.pdf`):* Mutual breach-and-cure clause with a 30-day cure period, flagged as low severity.
  - *Freelance contract template (`Sample-freelance-contract.pdf`):* Clause allowing both parties to end, change, or extend the agreement through a signed written agreement, flagged as medium severity.
- **Evaluation Caveats:**
  - Stage 2 was executed on October 24–25, prior to the FastEmbed migration, using the chunks retrieved at that time.
  - The four Freelance Writer rows were evaluated using cached responses; fresh API performance across the complete set without local caching has not been established.
  - Three GOV.UK ground-truth rows were corrected after the evaluation to match the exact PDF text and clause numbers: `termination` (Clauses `13.2.1` & `13.2.2`, swapped 30/90-day notice periods), `liability` (separated `14.4` mutual carve-outs/Management Charge from `14.5` Supplier uncapped indemnities and `10.5` IPR Claim indemnity; removed non-existent `14.2.4` and Clause `11`), and `payment_terms` (Clauses `4.9` & `4.11`, removed non-existent `4.12` and cross-contract wording).
  - The `liability` retrieval query in `analyze.py` was expanded **after** the initial labelling/rubric date (commit `73e0b6c`, October 26, 2026) to add legal fees, attorney fees, litigation expenses, and enforcement-cost reimbursement terms.
  - Ground-truth labels were created by one person and were not independently reviewed.
  - The offline retrieval evaluation script (`run_fastembed_retrieval_eval.py`), ground-truth dataset (`ground_truth_heldout.csv`), and labeling rubric (`ground_truth_rubric.md`) are committed in the repository; raw evaluation prediction logs and live evaluation run caches remain local.
  - Retrieval recall must never be combined with or called end-to-end model accuracy.

## Run Locally

### Requirements

- Python 3.14. Other Python versions have not been verified.
- Node.js for running the frontend locally.

### Backend

From the backend project root, create and activate a virtual environment.

**Windows PowerShell**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS/Linux**

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in the backend project root:

```env
GEMINI_API_KEY=your-key-here
```

Keep your API key private and never commit it.

Start the backend:

```bash
uvicorn main:app --reload
```

The API runs at `http://localhost:8000`. Interactive API documentation is available at `http://localhost:8000/docs`.

The first request may take longer because the embedding model needs to be downloaded.

### Frontend

Open a separate terminal:

```bash
cd frontend
npm install
npm run dev
```

The frontend runs at `http://localhost:5173`.

By default, the frontend talks to `http://localhost:8000`. Set `VITE_API_URL` if you need to use a different backend URL.

### Tests

From the backend project root, with the virtual environment activated:

```bash
pip install pytest
pytest
```

The test suite contains 81 tests across `test_api.py` (31), `test_extract.py` (44), and `test_analysis.py` (6), reporting 81 passed. It runs offline using pytest with mocked Gemini API calls and synthetic fixtures. Six dedicated unit tests in `test_analysis.py` verify core quote-verification behaviors (exact matches, whitespace normalization, fabricated quote rejection, fallback page correction, empty quotes, and non-risk skipping). Dedicated unit tests for scorecard filtering (verifying that unverified findings are excluded from the risk score) remain a pending improvement. Passing mocked tests verifies internal application paths; it does not guarantee that external Gemini requests will always succeed.

## Configuration

### Backend Environment Variables

| Variable                   | Default                 | Purpose                                                                                                                                  |
| -------------------------- | ----------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `GEMINI_API_KEY`           | Required                | Gemini API key. Never commit it.                                                                                                         |
| `CORS_ORIGINS`             | `http://localhost:5173` | Comma-separated list of allowed frontend origins. Configure the deployed frontend origin in production.                                  |
| `ENABLE_CACHE`             | `true`                  | Enables local-disk caching of findings (set to `false` in the live demo deployment). Cached results may contain contract quotes; disable caching when appropriate for the data's sensitivity. |
| `RATE_LIMIT_PER_MINUTE`    | `5`                     | Per-IP request limit for `/analyze`. `0` disables rate limiting.                                                                         |
| `MAX_CONCURRENT_ANALYSES`  | `2`                     | Maximum number of analyses allowed concurrently by the application.                                                                      |
| `TRUSTED_PROXIES`          | Empty                   | Proxy IPs whose `X-Forwarded-For` header is trusted for rate limiting. Configure carefully.                                              |
| `PYTHONUNBUFFERED`         | Not set                 | Setting this to `1` makes Python output appear promptly in logs. It affects output buffering, not the underlying analysis behavior.      |

### Frontend Environment Variables

| Variable       | Default                 | Purpose                                                                                                         |
| -------------- | ----------------------- | --------------------------------------------------------------------------------------------------------------- |
| `VITE_API_URL` | `http://localhost:8000` | Base URL of the backend API. Set this to the deployed backend URL in Vercel. It is read at build time.          |

## API

**Endpoint:** `POST /analyze?fake_mode=false`

Send a multipart form request with the PDF in a field named `file`. Interactive API documentation is available at `/docs` when the backend is running.

| Status | Meaning                                                             |
| ------ | ------------------------------------------------------------------- |
| 200    | Analysis completed successfully                                     |
| 400    | Invalid PDF type, empty file, or page limit exceeded                |
| 413    | File exceeds the 20 MiB size limit                                  |
| 422    | PDF could not be parsed or contains no extractable text             |
| 429    | Per-IP rate limit exceeded                                          |
| 503    | Analysis service unavailable, such as when a model request fails or the configured API key is missing |

> **Note:** A Gemini quota error can contain HTTP 429 in its error message while the API response itself has status 503. This happens because the analysis layer raises a quota-related `RuntimeError`, and the API currently maps that exception to HTTP 503. The original quota information is preserved in the message.

Exact error responses depend on the failure path and the application's exception handling.

## Deployment

### Backend — Render

The current Render service configuration uses:

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Root directory:** Repository root (left empty in Render settings).

Configure the required environment variables, including `GEMINI_API_KEY` and `CORS_ORIGINS`. In the live demo deployment, caching is disabled (`ENABLE_CACHE=false`) to avoid storing contract text or quotes on the server disk.

The free-tier instance used during development had a 512 MB RAM limit. To reduce memory pressure during deployment, the embedding stack was migrated from PyTorch-based SentenceTransformers to FastEmbed with ONNX Runtime.

### Frontend — Vercel

The current Vercel project configuration uses:

- **Root directory:** `frontend`
- **Framework preset:** Vite
- **Build output directory:** `dist`
- **API URL:** Set `VITE_API_URL` to the deployed Render backend URL.
- **Client-side routing:** `vercel.json` rewrites routes to `index.html`.

## Gemini Reliability Behavior

The model settings are defined in `analyze.py`.

- **Primary model:** `gemini-3.5-flash-lite`
- **Fallback model:** `gemini-3.8-flash`
- **Retries:** Temporary server errors (5xx) and network errors are retried after 5, 10, and 20 seconds, for up to four attempts per model.
- **Fallback:** If the primary model exhausts its retries for a handled server or network error, the fallback model is attempted with the same retry behavior.
- **Quota errors:** An HTTP 429 from the primary model is converted into a quota-related `RuntimeError`. The API currently returns this as HTTP 503 while preserving the quota message. The fallback is not attempted for this error, and a test verifies this behavior.

Skipping fallback for a quota error is an intentional design choice in the current implementation, not necessarily the only possible design. Gemini quotas can differ by model, so attempting the fallback could be considered in a future revision, with appropriate error handling and tests.

Model availability, demand, and quota can change. A model that works in one environment may still fail in another.

## Project History and Lessons

1. **Memory constraints during deployment:** The original SentenceTransformers and PyTorch dependency (`torch==2.14.1+cpu`) contributed to deployment memory pressure on Render's 512 MB free tier. Migrating to FastEmbed running on ONNX Runtime eliminated PyTorch from runtime dependencies. In local process profiling (`profile_memory.py` vs. `profile_memory_fastembed.py`), Resident Set Size (RSS) after importing, loading weights, and running a test embedding dropped from **~581 MB RSS** to **~204 MB RSS** (measured locally, not production Render telemetry). Together with a concurrency cap (default 2), these changes reduce the local embedding memory footprint and limit concurrent analyses. Their impact on production Render memory usage has not been independently measured. Parity was maintained on retrieval evaluation, with FastEmbed achieving a 9/10 top-4 hit rate across the 10 positive cases, matching the SentenceTransformers baseline.
2. **Gemini availability errors:** During development, direct requests to `gemini-3.8-flash` returned HTTP 503 (high demand), while `gemini-3.5-flash-lite` returned HTTP 200 with the tested API key. The model order was changed, and a real PDF analysis subsequently succeeded through the deployed API.
3. **Testing external dependencies:** A successful Playground request does not guarantee that the deployed API key, model, quota, and runtime will behave identically. Test the actual deployed endpoint and log retry, fallback-entry, and fallback-failure decisions.
4. **Unresolved production logging behavior:** Some earlier production failures did not show the expected retry/fallback log messages. Python output buffering was considered a possible explanation, but this was not conclusively verified. Setting `PYTHONUNBUFFERED=1` on Render is a low-cost way to make logs appear promptly; it does not establish or fix the underlying cause of the earlier failures.

## Known Limitations

- **Not legal advice:** Findings are informational and intended for learning and demonstration. They do not replace review by a qualified legal professional.
- **Retrieval Sensitivity to Document Structure:** Highly structured documents with extensive Tables of Contents can generate short micro-chunks that match semantic queries and displace substantive clauses during retrieval. Conversely, short contracts (under 3,000 characters) become a single chunk, making top-4 retrieval trivial.
- **Evaluation Set Scope:** The 90% retrieval hit rate and 85% classification accuracy reflect a small benchmark of 5 contracts (20 contract-category pairs). With only 10 positive examples, one row changes the rate by 10 percentage points. These results indicate pipeline behavior on the sample set but do not guarantee equivalent performance across arbitrary commercial contracts.
- **Model Quality Comparison is Incomplete:** The lighter primary model (`gemini-3.5-flash-lite`) has not been comprehensively compared against the fallback model (`gemini-3.8-flash`) on a representative contract evaluation set.
- **Text-Based PDFs Only:** Scanned/image-only PDFs are not supported. The application has a 30-page limit and a 20 MiB file-size limit.
- **Quote-Verification Limitations:** `verify_quote` performs whitespace normalization and page-by-page substring matching. It does not perform case folding or normalize curly vs. straight quotation marks. Quotes spanning a page break or containing case/quote differences may fail verification and be excluded from the scorecard. Additionally, while core quote-verification matching and page-correction behaviors are covered by six unit tests in `test_analysis.py`, dedicated tests for scorecard filtering (verifying that unverified findings are excluded from the final score) are not yet present in the test suite.
- **Local Disk Caching & Privacy:** The application defaults to `ENABLE_CACHE=true`, which writes analysis findings and contract quotes to local disk. The live Render demo deployment has caching disabled (`ENABLE_CACHE=false`), but in other environments handling sensitive data, caching must be explicitly turned off.
- **Cold Starts:** On container platforms with free-tier scale-to-zero behavior, cold starts can delay the initial request while the container boots and downloads ONNX embedding weights.
- **Unpinned Dependencies:** Dependencies in `requirements.txt` are not pinned. Before a future redeployment after a long pause, test and pin compatible versions.
- **External Service Reliability:** Gemini requests may fail because of quota limits, temporary server errors, network issues, or model availability.
- **Deployment Diagnosis:** The exact cause of the earlier missing-fallback-log behavior remains unresolved.

## Future Improvements

- Expand the evaluation set and compare primary/fallback model outputs.
- Add focused unit tests for scorecard filtering of unverified findings.
- Add regression tests for more retrieval misses and quote-verification edge cases.
- Pin and periodically test dependency versions before redeployment.
- Revisit quota-error fallback behavior if model-specific quota handling becomes a priority.
- Add persistent storage and authentication only if the project evolves beyond its current demo scope.
