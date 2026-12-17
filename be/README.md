# Scanofy Backend

Viewer block editing requires Alembic revision `202612070001` (`alembic upgrade head`).
See [block corrections](../docs/BLOCK_CORRECTIONS.md) for the API and source/revision rules.

Hierarchy API/editing requires revision `202612090002` (`alembic upgrade head`).
See [Hierarchy Builder v1](../docs/HIERARCHY_BUILDER.md): build/read source-bound
trees from the current reader preview, without another OCR call.

VLM workers now use [bounded image/request transport and failure diagnostics](../docs/VISION_TRANSPORT.md).
Defaults match local Vintern's 16 MiB image / 24 MiB request limits; new settings
are listed in `.env.example`. Partial output remains unpublished.

Backend for the Vietnamese Educational Document Intelligence System.

## Runtime

- Python 3.11
- Environment file: `be/.env`
- Local tests use an isolated in-memory SQLite database and never use Neon.

## Run Locally

```bash
cd be
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

Use `DATABASE_URL` for Neon Postgres. For quick local smoke tests, set:

```env
DATABASE_URL=sqlite:///./scanofy_dev.db
```

Run the backend checks:

```powershell
python -m pytest
```

Read-only engine diagnostics (no inference/download):

```powershell
.\.venv\Scripts\python.exe -m app.commands.engine_status
```

VLM readiness probes the configured `/models` endpoint and verifies the model ID.
CPU background jobs default to one concurrent pipeline across API processes sharing
`WORKER_LOCK_DIR`; adjust `CPU_MAX_CONCURRENT_JOBS` only after measuring RAM use.
See [CPU operation and limitations](../docs/MULTI_ENGINE.md#vận-hành-cpu-và-admission-control).

## Week 1 Endpoints

- `GET /health`
- `POST /documents/upload`
- `GET /documents`
- `GET /documents/{document_id}`
- `GET /documents/{document_id}/status`
- `DELETE /documents/{document_id}`

MinerU parsing, Page/Block/Span normalization and the hierarchy backend are operational.
The reader supports tree navigation and editing. RAG and education features remain to be implemented.

- `GET /documents/{document_id}/tree`
- `POST /documents/{document_id}/tree/build` (JSON `{}` or expected source fingerprint)
- `GET /documents/{document_id}/tree/nodes/{node_id}`
- `PATCH /documents/{document_id}/tree/nodes/{node_id}` (source/tree fingerprints, title, parent)
- `GET /documents/{document_id}/tree/nodes/{node_id}/chunks`
- `POST /documents/{document_id}/tree/nodes/{node_id}/chunks/build` (source/tree fingerprints)
- `GET /documents/{document_id}/chunks/{chunk_id}` (immutable history and current flag)

See [node chunking](../docs/NODE_CHUNKING.md) for exact source ranges, versioning
and limits. No new migration or model invocation is needed for chunk preparation.

- `GET /documents/{document_id}/tree/nodes/{node_id}/summaries`
- `POST /documents/{document_id}/tree/nodes/{node_id}/summaries/build`
- `GET /documents/{document_id}/summaries/{summary_id}`

[Node summaries](../docs/NODE_SUMMARIES.md) use an opt-in OpenAI Responses adapter
with source-validated quotations, versioned cache and history. Configure the
`SUMMARY_*` settings in `.env.example`; see [Qwen setup and quota diagnosis](../docs/QWEN_API.md)
for the current Groq configuration and live smoke checks.
No additional migration is required.

## MinerU Integration

MinerU 4.2.3 is invoked through its local `mineru-kit` CLI. It may be installed
in the backend virtual environment when a single environment is preferred.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-mineru.txt
.\.venv\Scripts\mineru-kit.exe parse --help
```

Configure the backend:

```env
MINERU_ENABLED=true
MINERU_COMMAND=mineru-kit
MINERU_OUTPUT_DIR=storage/mineru_outputs
MINERU_OCR_MODE=auto
MINERU_TIMEOUT_SECONDS=900
```

The adapter uses local parsing with automatic OCR mode and exports a ZIP that
contains Markdown, middle JSON, structured JSON, and image assets. PDF/DOCX
uploads routed to MinerU are parsed, stored in
`ocr_outputs`, and normalized into `pages`, `blocks`, and `spans`.

Each parse retains its own artifacts, source hash and CLI version. Missing or
invalid output fails explicitly; the original document remains readable.
See [MinerU pipeline and recovery commands](../docs/MINERU_PIPELINE.md) for
supported artifacts, API access, renormalization, real smoke tests and diagrams.

MinerU now executes through the shared engine registry/orchestrator. See
[orchestration architecture and extension contract](../docs/ENGINE_ORCHESTRATION.md).
PaddleOCR CPU now handles images/scanned PDFs through the same registry.
Install its optional dependencies in the existing environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-paddleocr.txt
```

See [PaddleOCR setup, geometry and real smoke results](../docs/PADDLEOCR_PIPELINE.md).
Chandra and Vintern service adapters are registered; they require configured
OpenAI-compatible inference endpoints. Vintern has now passed real CPU inference
and the upload pipeline on a short synthetic image; Chandra remains untested.
See [Vintern CPU setup and measurements](../ai/serve/VINTERN_CPU.md).
See [multi-engine usage, readiness and attempt history](../docs/MULTI_ENGINE.md).
The processing pipeline also applies [quality gate v1](../docs/QUALITY_GATE.md)
before publishing. It records review reasons and uses the selected fallback for
rejected results; initial Paddle confidence thresholds require pilot calibration.
Optional [CPU deskew](../docs/DESKEW.md) is available for PaddleOCR with
`PADDLEOCR_DESKEW_ENABLED=true`; it preserves the source and maps OCR geometry
back to the original page. It remains off by default pending pilot evaluation.
For ground-truth datasets, CER/WER, coverage and controlled deskew comparisons,
see the [OCR evaluation harness](../docs/OCR_EVALUATION.md). It runs isolated
adapters without writing to the application database.

After updating, run the additive migration before starting the API:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```
