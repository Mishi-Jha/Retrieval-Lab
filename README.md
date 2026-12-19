# Retrieval Lab

**Live demo: [retrieval-lab-sandy.vercel.app](https://retrieval-lab-sandy.vercel.app/)**. It runs on free
hosting: the first request after an idle period can take about a minute while the backend wakes up,
uploads are limited to 2 MB, and data resets when the backend restarts. See [Deployment](#deployment).

Retrieval Lab is an experimentation platform for understanding **why a RAG system retrieves the wrong
information**. Upload documents, index them under different retrieval configurations (chunking strategy,
chunk size and overlap, embedding model), run the same queries against all of them, and compare the
results with standard retrieval metrics.

Most wrong RAG answers are retrieval failures: the passage with the answer never reached the model.
Retrieval Lab makes those failures visible:

- **Search**: run one query against up to three configurations side by side and inspect every
  retrieved chunk with its score breakdown (vector vs. BM25), source file, chunk position and
  character offsets.
- **Evaluate**: label queries with expected answer phrases, then measure Precision@K, Recall@K, MRR and
  latency for every combination of index × search method.
- **Dashboard**: compare all experiments in charts and a sortable table, and drill down into which
  chunks each query got right or wrong.

## Screenshots

A walkthrough on a real document: the 675-page textbook *Operating Systems: Three Easy Pieces*,
evaluated with 8 questions about memory segmentation.

**1. Documents**: upload the PDF. The app extracted about 1.5 million characters of text.

![Documents page with the uploaded textbook](docs/screenshots/documents.png)

**2. Indexes**: the same book indexed three ways: fixed 200-character windows, recursive 500/50 and
sentence 400/80 chunking.

![Indexes page with three ready indexes](docs/screenshots/indexes.png)

**3. Search**: "explain segmentation" against the sentence 400 index with three search methods.
Vector search returns passages that explain segmentation. BM25 ranks the table of contents and an
unrelated chunk highly because they repeat the keyword. Hybrid combines the two scores, shown as
`vec` and `bm25` on each result.

![Search page with three configurations side by side](docs/screenshots/search.png)

**4. Test set**: 8 questions, each labelled with expected answer phrases taken from the book.

![Test set of segmentation questions with expected phrases](docs/screenshots/test-set.png)

**5. Experiments**: 3 indexes × 3 search methods at K=5.

![Experiment results table](docs/screenshots/experiments.png)

What the results show:

- **Sentence chunking wins on recall** (47.9% with vector search) and is the only configuration with
  no answers split across chunks.
- **Fixed 200-character chunks have the best MRR** (0.292): small chunks rank precisely, but one
  answer was cut in half at a chunk boundary.
- **Recursive 500/50 split two answers**, even though its chunks are larger, because of where its
  boundaries fell.
- **BM25 is the fastest** (about 5–10 ms, versus 19–47 ms when the query must be embedded), but it
  ranks the correct chunk lower than vector search.

**6. Dashboard**: the same experiments as charts, with the best configuration for each metric.

![Dashboard comparing retrieval quality and latency](docs/screenshots/dashboard.png)

## Features

| Area | What it does |
|---|---|
| Ingestion | Upload PDF, TXT and Markdown. Text is extracted (pypdf for PDFs) and cleaned: Unicode normalisation, re-joined hyphenated line breaks, whitespace cleanup, Markdown syntax stripped. |
| Chunking | **fixed** (sliding character windows), **recursive** (paragraph → line → sentence → word), **sentence** (packs whole sentences). Each supports overlap, and every chunk keeps exact character offsets into its source. |
| Embeddings | Sentence Transformers: `all-MiniLM-L6-v2`, `multi-qa-MiniLM-L6-cos-v1` and `BAAI/bge-small-en-v1.5`. bge models get their recommended query instruction. |
| Vector store | ChromaDB (persistent, cosine distance), with one collection per index. |
| Retrieval | **Vector** search, **BM25** (Okapi BM25, k1=1.5, b=0.75) and **Hybrid** (min-max-normalised weighted fusion with an adjustable α). |
| Evaluation | Precision@K, Recall@K, MRR, Hit Rate, mean/p50/p95 latency, plus detection of answers split by chunking. |
| Metadata | SQLite stores documents, chunks, indexes, test sets, experiments and per-query results. |

## Project structure

```
Retrieval Lab/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app factory, wiring
│   │   ├── config.py          # settings (env vars)
│   │   ├── database.py        # SQLite schema + helpers
│   │   ├── schemas.py         # Pydantic request/response models
│   │   ├── routers/           # documents, indexes, search, test_sets, experiments
│   │   └── services/
│   │       ├── extraction.py  # PDF/TXT/MD text extraction + cleaning
│   │       ├── chunking.py    # fixed / recursive / sentence chunkers
│   │       ├── embeddings.py  # Sentence Transformers wrapper
│   │       ├── vector_store.py# ChromaDB wrapper
│   │       ├── indexing.py    # chunk → embed → store pipeline
│   │       ├── bm25.py        # Okapi BM25
│   │       ├── retrieval.py   # vector / BM25 / hybrid search
│   │       └── evaluation.py  # relevance, metrics, experiment runner
│   ├── tests/                 # pytest suite
│   ├── sample_data/           # demo documents + labelled test set
│   └── scripts/seed_demo.py   # loads the demo through the API
└── frontend/
    └── src/
        ├── api.js             # backend client
        ├── lib.js             # hooks and formatting helpers
        ├── components/        # UI kit, charts, experiment table/detail
        └── pages/             # Documents, Indexes, Search, Evaluate, Dashboard
```

## Setup

Requirements: **Python 3.11+** and **Node.js 20+**.

### Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Windows cmd:        .venv\Scripts\activate.bat
# macOS/Linux:        source .venv/bin/activate
pip install -r requirements.txt
```

> Windows PowerShell 5.1 does not support `&&` between commands: run each command on its own line.
> If `Activate.ps1` is blocked by the execution policy, call `.\.venv\Scripts\python.exe` directly instead.

The first time an index is built with a model, Sentence Transformers downloads it from the Hugging Face
Hub (roughly 90–130 MB per model). After that it is cached locally.

### Frontend

```bash
cd frontend
npm install
```

## Running

Start the API (port 8000). The commands below assume the virtualenv is activated; on Windows PowerShell
you can skip activation and call the venv's Python directly:

```bash
cd backend
uvicorn app.main:app --port 8000
```

```powershell
# Windows PowerShell (no activation needed)
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Start the UI (port 5173) in a second terminal:

```bash
cd frontend
npm run dev
```

Open **http://localhost:5173**. The Vite dev server proxies `/api` to the backend.
Interactive API docs are at **http://localhost:8000/docs**.

### Load the demo (optional)

With the API running:

```bash
cd backend
python scripts/seed_demo.py
# Windows PowerShell: .\.venv\Scripts\python.exe scripts\seed_demo.py
```

This uploads the three sample documents in `backend/sample_data/`, builds four contrasting indexes
(tiny fixed-size chunks, recursive, sentence-based, and recursive with bge), creates a 12-query test
set and runs all 12 experiments. Then open the **Dashboard** tab. Expect the tiny fixed-size chunks to
score clearly worse and to report answers split by chunking.

## Typical workflow

1. **Documents**: upload files and check the extracted text.
2. **Indexes**: create several configurations over the same documents, for example `fixed 200/0` vs.
   `recursive 500/50` vs. `sentence 400/80`, or the same chunking with different models. Use
   **Chunks** to see exactly how each document was split.
3. **Search**: run a query against configurations side by side. Compare scores, see which chunks only
   one method finds, and adjust the hybrid α.
4. **Evaluate**: create a test set, add questions with expected answer phrases, select indexes and
   methods, and run the experiments.
5. **Dashboard**: compare results, sort by metric, and click an experiment to see per-query hits and misses.

## How evaluation works

Chunks differ between indexes, so relevance cannot be labelled per chunk. Instead each test query
carries labels that are **independent of chunking**:

- **Expected phrases**: a retrieved chunk is relevant if it contains any of these phrases. Matching
  ignores case, punctuation and whitespace.
- **Relevant documents** (optional): restricts relevance to chunks from these documents. With no
  phrases, any chunk from these documents counts.

For a query with top-k results:

| Metric | Definition |
|---|---|
| Precision@K | relevant results in top k ÷ k |
| Recall@K | relevant results in top k ÷ all relevant chunks in the index (capped at 1) |
| MRR | mean over queries of 1 / rank of the first relevant result (0 if none) |
| Hit rate | share of queries with at least one relevant result |
| Latency | wall-clock time of the search call, including query embedding (mean, p50, p95) |

**Answers split by chunking.** If no chunk in an index contains an expected phrase in full, the query is
flagged and its recall is 0 for every search method. That points at the chunking, not the retriever, as
the cause of the failure.

Note: when each query has a single relevant chunk, Precision@K cannot exceed 1/K. Compare precision
between configurations, not against 1.0.

**Latency** excludes one-time costs: model loading and warm-up, and building the in-memory BM25 index.
Torch is limited to 4 CPU threads (`RL_TORCH_THREADS`), because waking many idle threads added hundreds
of milliseconds to single-query latency in testing.

## Hybrid search

Both retrievers produce candidates (top `max(4k, 20)` each). Every candidate gets *both* scores: vector
similarity is computed for BM25-only candidates from their stored embeddings. Each score is min-max
normalised over the candidate pool, and the final score is

```
score = α · vector_norm + (1 − α) · bm25_norm
```

α = 1 reproduces vector search and α = 0 reproduces BM25. The UI shows both raw component scores for
every hybrid result.

## API overview

| Method & path | Purpose |
|---|---|
| `GET /api/health`, `GET /api/options` | health check; available models, strategies and methods |
| `POST/GET /api/documents`, `GET/DELETE /api/documents/{id}` | upload, list, read and delete documents |
| `POST/GET /api/indexes`, `GET/DELETE /api/indexes/{id}` | build an index (async, poll `status`), list, inspect, delete |
| `GET /api/indexes/{id}/chunks` | browse chunks (`document_id`, `limit`, `offset`) |
| `POST /api/search` | `{index_id, query, method, top_k, alpha}` → ranked chunks + latency |
| `POST/GET /api/test-sets`, `GET/DELETE /api/test-sets/{id}` | manage labelled query sets |
| `POST /api/test-sets/{id}/queries`, `DELETE …/queries/{qid}` | add and remove queries |
| `POST /api/experiments` | run one experiment |
| `POST /api/experiments/batch` | run every index × method combination |
| `GET /api/experiments[?test_set_id=]`, `GET/DELETE /api/experiments/{id}` | list (dashboard), per-query detail, delete |

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `RL_DATA_DIR` | `backend/data` | where SQLite, ChromaDB and uploaded files are stored |
| `RL_MAX_UPLOAD_MB` | `20` | upload size limit |
| `RL_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | allowed browser origins when calling the API directly |
| `RL_TORCH_THREADS` | `4` | CPU threads used for embedding |
| `RL_MAX_LOADED_MODELS` | `0` (no limit) | embedding models kept in memory at once; least recently used is unloaded |
| `VITE_BACKEND_URL` | `http://127.0.0.1:8000` | backend address the Vite dev proxy forwards to |

To offer more embedding models, add any Sentence Transformers model name to `DEFAULT_EMBEDDING_MODELS`
in `backend/app/config.py`.

| Variable (frontend build) | Default | Meaning |
|---|---|---|
| `VITE_API_URL` | *(unset)* | public backend URL for a deployed frontend; unset means use the dev proxy |

## Deployment

The two halves deploy separately. The backend needs PyTorch, the embedding models and a writable
disk, which serverless platforms such as Vercel do not provide.

| Part | Host | Notes |
|---|---|---|
| Frontend | [Vercel](https://vercel.com) | static Vite build, redeployed on every push to `main` |
| Backend | [Render](https://render.com) (Docker, free instance) | built from `backend/Dockerfile` |

### Backend on Render

1. **New → Web Service**, then connect the GitHub repository.
2. Set **Root Directory** `backend`, **Language** `Docker` and **Instance Type** `Free`.
3. Add these environment variables:

   | Key | Value | Why |
   |---|---|---|
   | `RL_MAX_LOADED_MODELS` | `1` | keep one embedding model in memory (the free instance has 512 MB) |
   | `RL_TORCH_THREADS` | `1` | the free instance has a fraction of one CPU |
   | `MALLOC_ARENA_MAX` | `2` | lowers Python's memory use |
   | `RL_MAX_UPLOAD_MB` | `2` | large PDFs take too long to embed on a free CPU |
   | `RL_CORS_ORIGINS` | your Vercel URL | for example `https://retrieval-lab.vercel.app`, no trailing slash |

4. Under **Advanced**, set **Health Check Path** to `/api/health`, then click **Create Web Service**.
   The first build takes about 10 minutes. The backend URL looks like
   `https://retrieval-lab-api.onrender.com`.

Render rebuilds the backend on every push to `main`.

Measured on the live free instance with a sample document: the first index build took about 50
seconds, mostly loading the embedding model. Searches took about 100 ms for vector, under 1 ms for
BM25 and about 50 ms for hybrid. Switching to another embedding model reloads it, so the first
request with a new model is slower. These settings also hold up when Docker limits the container to
the free instance's 512 MB RAM and 0.1 CPU.

The same image also runs on Hugging Face Spaces: `backend/README.md` holds the Space configuration,
and the image listens on port 7860 by default.

### Frontend on Vercel

1. **Add New → Project**, then import the GitHub repository.
2. Set **Root Directory** to `frontend`. Vercel detects Vite and uses `npm run build` with output
   `dist`.
3. Under **Environment Variables**, add `VITE_API_URL` = the Render backend URL.
4. Click **Deploy**. Every later push to `main` redeploys automatically.

### Limitations of the free hosting

- **Small documents only.** The free instance has little CPU and memory, so a large PDF such as a
  textbook takes far too long to embed. Use the deployment as a demo, and run locally for real
  experiments.
- **Sleeps when idle.** After about 15 minutes without traffic, the next request waits about a
  minute while the service starts.
- **Data is not permanent.** The disk resets on every restart or redeploy, which removes uploaded
  documents, indexes and experiments.
- **There is no authentication.** Anyone with the link can upload and delete data.

## Tests

```bash
cd backend
pytest
```

The suite covers extraction, all chunkers, BM25, the metrics, and every API flow (upload → index →
search → evaluate). API tests use a deterministic fake embedder so they run in seconds.
`tests/test_real_embeddings.py` additionally loads a real Sentence Transformers model; it is skipped
if the model cannot be loaded, for example when offline without a cached model.

Frontend checks:

```bash
cd frontend
npm run lint
npm run build
```

## Design notes and limitations

- Index builds run as FastAPI background tasks in the API process. This is fine for an MVP with
  documents up to a few hundred pages; large corpora would need a proper job queue.
- Chunk sizes are measured in characters, not tokens, so the numbers are model-independent and easy to read.
- BM25 indexes are kept in memory and rebuilt on first use after a restart (milliseconds for typical corpora).
- Scanned PDFs without a text layer have no extractable text and are rejected. OCR is out of scope.
