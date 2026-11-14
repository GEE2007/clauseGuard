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

- **Retrieval instead of full-contract prompts:** Only the most relevant chunks are sent to the model, keeping prompts smaller.
  - **Offline retrieval evaluation:** Across 20 contract-category pairs from 5 held-out contracts, the target risk clause appeared in the top 4 chunks for 9 of the 10 positive cases (90.0% hit rate) with zero Gemini API calls. The single retrieval miss was `payment_terms` in `General Terms v1.0 (HTML) - GOV.UK.pdf`, where operative set-off clauses (4.11 and 4.12) ranked 5th because two Table of Contents micro-chunks occupied ranks 3 and 4. (The denominator includes only cases where an operative adverse clause was present.)
  - **Separate live model evaluation:** In a separate end-to-end evaluation using Gemini on retrieved chunks, the model produced 9 True Positives, 1 False Negative, 2 False Positives, and 8 True Negatives. The single False Negative was `liability` in the same GOV.UK contract, where the uncapped indemnity clause was retrieved at rank 1 but Gemini failed to flag it. Furthermore, some results (rows 10–13) were served from a local cache, so fresh-model performance across the complete set is not established. Retrieval recall must never be combined with or called end-to-end model accuracy.
- **Deterministic quote verification:** Quote verification is a deterministic Python whitespace-normalized substring check, not LLM self-correction or semantic verification. The model must quote the contract text verbatim. The backend checks the reported page first, searches other pages if needed, corrects the reported page number when found elsewhere, and excludes unverified findings from the scorecard.
- **Evaluation reproducibility:** The offline retrieval evaluation script and ground-truth files are local development artifacts and are not included in the committed repository.
- **Simulated mode:** `fake_mode=true` runs the pipeline with deterministic synthetic findings and no Gemini calls. Results are clearly labelled as simulated.
- **Safeguards:** 20 MB file-size limit, 30-page limit, PDF magic-byte validation, scanned-PDF rejection, per-IP rate limiting, and a cap on concurrent analyses.

## Tech Stack

| Layer       | Technology                                                                                           |
| ----------- | ---------------------------------------------------------------------------------------------------- |
| Frontend    | React 19, Vite, React Router; deployed on Vercel                                                     |
| Backend     | FastAPI, Uvicorn; deployed on Render                                                                 |
| PDF parsing | pdfplumber                                                                                           |
| Retrieval   | FastEmbed (all-MiniLM-L6-v2, ONNX Runtime) + FAISS (`IndexFlatIP` with L2-normalized vectors for exact cosine similarity) |
| LLM         | Google Gemini via the `google-genai` SDK                                                             |

## Run Locally

### Requirements

- Python 3.14 (tested locally with Python 3.14.5; the Render build used CPython 3.14). Other Python versions have not been verified.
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

The current local test suite reports 75 passed, 7 warnings. It runs offline using pytest with mocked Gemini API calls and synthetic fixtures.

Quote verification is implemented as deterministic Python whitespace-normalized string matching, but there are no dedicated unit tests for its edge cases (such as whitespace normalization, cross-page quotes, fallback page correction, or scorecard exclusion). Passing mocked tests verifies internal application paths; it does not guarantee that external Gemini requests will always succeed.

## Configuration

### Backend Environment Variables

| Variable                   | Default                 | Purpose                                                                                                                                  |
| -------------------------- | ----------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `GEMINI_API_KEY`           | Required                | Gemini API key. Never commit it.                                                                                                         |
| `CORS_ORIGINS`             | `http://localhost:5173` | Comma-separated list of allowed frontend origins. Configure the deployed frontend origin in production.                                  |
| `ENABLE_CACHE`             | `true`                  | Enables local-disk caching of findings. Cached results may contain contract quotes; disable caching when appropriate for the data's sensitivity. |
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
| 413    | File exceeds the 20 MB size limit                                   |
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

Configure the required environment variables, including `GEMINI_API_KEY` and `CORS_ORIGINS`.

The free-tier instance used during development had a 512 MB RAM limit. This prompted the migration from PyTorch-based SentenceTransformers to FastEmbed with ONNX Runtime to avoid out-of-memory crashes during deployment.

### Frontend — Vercel

The current Vercel project configuration uses:

- **Root directory:** `frontend`
- **Framework preset:** Vite
- **Build output directory:** `dist`
- **Node.js build version:** 24.x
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

1. **Memory constraints during deployment:** The original SentenceTransformers and PyTorch dependency caused memory-related deployment failures and OOM crashes on Render's 512 MB free tier. Migrating to FastEmbed running on ONNX Runtime eliminated the heavy PyTorch dependency and reduced embedding memory overhead, allowing the service to run stably. (Historical resident set size (RSS) was not formally logged, so exact memory figures and percentage reductions are not claimed.) Retrieval evaluation hit rate remained 9/10 among the 10 positive cases in the held-out offline retrieval evaluation.
2. **Gemini availability errors:** During development, direct requests to `gemini-3.8-flash` returned HTTP 503 (high demand), while `gemini-3.5-flash-lite` returned HTTP 200 with the tested API key. The model order was changed, and a real PDF analysis subsequently succeeded through the deployed API.
3. **Testing external dependencies:** A successful Playground request does not guarantee that the deployed API key, model, quota, and runtime will behave identically. Test the actual deployed endpoint and log retry, fallback-entry, and fallback-failure decisions.
4. **Unresolved production logging behavior:** Some earlier production failures did not show the expected retry/fallback log messages. Python output buffering was considered a possible explanation, but this was not conclusively verified. Setting `PYTHONUNBUFFERED=1` on Render is a low-cost way to make logs appear promptly; it does not establish or fix the underlying cause of the earlier failures.

## Known Limitations

- **Not legal advice:** Findings are informational and should be reviewed by a qualified professional.
- **Retrieval can miss clauses:** The model only evaluates the chunks retrieved for each risk category. The 9/10 result measures Stage 1 offline retrieval recall among 10 positive cases in an evaluation set, not end-to-end classification accuracy. It does not guarantee that relevant clauses will always be retrieved.
- **Model quality comparison is incomplete:** The lighter primary model has not been comprehensively compared against the fallback model on a representative contract evaluation set.
- **Text-based PDFs only:** Scanned/image-only PDFs are not supported. The application has a 30-page limit and a 20 MB file-size limit.
- **Quote-verification testing:** Quote verification is implemented via deterministic Python whitespace-normalized string matching, but dedicated unit tests for edge cases such as cross-page quotes, fallback-page correction, and unverified-finding exclusion are not yet present in the test suite.
- **Caching and sensitive data:** When caching is enabled, findings — including contract quotes — may be stored on the server's local disk. Avoid uploading confidential or personally identifiable contracts to the public demo.
- **Cold starts:** Render's free tier may sleep when idle. A cold start can make the first request slower, including time spent downloading the embedding model.
- **Unpinned dependencies:** Dependencies in `requirements.txt` are not pinned. Before a future redeployment after a long pause, test and pin compatible versions.
- **External service reliability:** Gemini requests may fail because of quota limits, temporary server errors, network issues, or model availability.
- **Deployment diagnosis:** The exact cause of the earlier missing-fallback-log behavior remains unresolved.

## Future Improvements

- Expand the held-out evaluation set and compare primary/fallback model outputs.
- Add focused unit tests for quote verification and scorecard filtering.
- Add regression tests for more retrieval misses and quote-verification edge cases.
- Pin and periodically test dependency versions before redeployment.
- Revisit quota-error fallback behavior if model-specific quota handling becomes a priority.
- Add persistent storage and authentication only if the project evolves beyond its current demo scope.