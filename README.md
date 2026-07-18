# ArXiv RAG — AI Research Assistant

A local Retrieval-Augmented Generation system that ingests, indexes, and answers questions about AI/ML research papers from arXiv. Features a multi-agent orchestration pipeline using LangGraph, local LLMs via Ollama, and vector search with Qdrant.

## Features

- Ingest papers by arXiv ID or keyword search
- Two query modes: classic single-pass RAG or multi-agent pipeline
- Agent mode: supervisor classifies intent, researcher retrieves with 3 strategies (rewrite, HyDE, fusion), analyst validates with cross-encoder, generator answers, critic reviews
- Streaming responses with real-time agent reasoning traces
- Papers management UI — list, add, delete papers with full metadata
- Three-layer hallucination defense: relevance score gate, cross-encoder threshold, refusal pattern detection
- Fully local — no API keys, no cloud dependencies

## Architecture

```
React Frontend  ── HTTP ──>  FastAPI  ──>  Ollama (embed + generate)
                  :5173        :8000      ─>  Qdrant (vector DB)
                                     ─>  HuggingFace (cross-encoder)
```

```
arxiv-rag/
├── src/
│   ├── api/              FastAPI routes + app factory
│   ├── agents/           LangGraph multi-agent system (5 nodes)
│   ├── retrieval/        Classic RAG engine + cross-encoder reranker
│   ├── ingestion/        Download, parse, chunk, embed pipeline
│   ├── vectorstore/      Abstract vector store + Qdrant provider
│   ├── schemas/          Pydantic models for request/response
│   ├── evaluation/       RAGAS metrics (lazy-loaded)
│   └── frontend/         React + Vite + TypeScript + Tailwind CSS
├── data/                 Raw PDFs and evaluation datasets
├── docker-compose.yml    Qdrant + Ollama services
└── requirements.txt      Python dependencies
```

## Setup

**Prerequisites:** Python 3.11+, Node.js 20+, Docker

```bash
git clone <https://github.com/Omar75566/arxiv-rag>
cd arxiv-rag

# Start infrastructure (Qdrant + Ollama)
docker compose up -d

# Pull LLM models
ollama pull nomic-embed-text
ollama pull qwen2.5:3b

# Install backend dependencies
pip install -r requirements.txt

# Start backend
uvicorn src.api.app:app --reload --port 8000

# In a separate terminal, start frontend
cd src/frontend
npm install
npm run dev
```

Open http://localhost:5173

## Usage

### Ingest a Paper

1. Click "Add Paper" in the sidebar
2. Enter an arXiv ID (e.g., `2301.12345`) or a search query (e.g., `transformer attention`)
3. The backend downloads the PDF, extracts text, chunks it, embeds it, and stores it in Qdrant
4. Progress is shown in real-time with polling

### Ask a Question

Type a question in the chat input. The system retrieves relevant chunks from ingested papers and generates an answer with citations.

Two modes are available:
- **Classic mode:** Single-pass retrieval + generation
- **Agent mode (default):** Multi-agent pipeline with reasoning traces visible in the UI

### Query Modes

| Mode | How to Enable | Description |
|------|---------------|-------------|
| Classic | `agent_mode: false` | Single-pass: embed, search, rerank, generate |
| Agent | `agent_mode: true` (default) | Multi-agent: supervisor, researcher, analyst, generator, critic |

## Agent Pipeline

The agent mode uses a LangGraph `StateGraph` with 5 nodes:

```
query
  │
  v
Supervisor ──> Researcher ──> Analyst ──> Generator ──> Critic
(keyword       (retrieval     (validate     (LLM          (review
 intent)       strategies)     chunks)       answer)       answer)
                                                          │
                                                          v
                                                     PASS / FAIL
                                                     (max 2 retries)
```

1. **Supervisor** — Keyword-based intent classification: factual, comparative, or deep. Pure string matching — zero LLM calls, completes in under 1ms.
2. **Researcher** — Selects retrieval strategy by intent:
   - Factual: rewrite query + embed + search (1 variation)
   - Comparative: fusion search (3 variations, parallel via asyncio.gather)
   - Deep: HyDE + fusion search with RRF merge
3. **Analyst** — Cross-encoder scores all retrieved chunks. Drops chunks below 0.5 relevance threshold. Always routes to generator (even with empty chunks, which produces a refusal message).
4. **Generator** — Builds prompt from validated chunks, calls LLM, enforces refusal patterns. Refusal is citation-gated: if the LLM refuses but cites documents, the answer is kept.
5. **Critic** — LLM reviews answer for hallucination, citation accuracy, and completeness. Skipped entirely for factual queries (saves one LLM call on ~80% of requests). Defaults to PASS unless clear hallucination found. Max 2 iterations.

### Retrieval Strategies

- **Simple** — Direct embedding + cosine search against Qdrant
- **Rewrite** — LLM rewrites the question into a search-optimized query, then embeds and searches
- **HyDE** (Hypothetical Document Embeddings) — LLM generates a hypothetical passage that would answer the question, embeds that passage, and searches with it
- **Fusion** — LLM generates 3 query variations, embeds all in parallel, merges results with Reciprocal Rank Fusion

## Tools and Technologies

### Backend
- **FastAPI** — REST API framework with async support

### AI and Machine Learning
- **Ollama** — Local LLM runtime (Docker)
- **nomic-embed-text** — Text embedding model (768-dim, via Ollama)
- **qwen2.5:3b** — Chat model for generation and agent tasks (via Ollama)
- **cross-encoder/ms-marco-MiniLM-L-6-v2** — Cross-encoder reranker (HuggingFace)
- **LangChain Text Splitters** — Recursive character text chunking
- **LangGraph** — State graph framework for multi-agent orchestration

### Vector Database
- **Qdrant** — Vector similarity search with cosine distance


### Frontend
- **React 19** — UI library
- **Vite** — Build tool and dev server
- **TypeScript** — Type-safe JavaScript
- **Tailwind CSS v4** — Utility-first CSS framework
- **React Markdown** — Markdown rendering for LLM responses

### Infrastructure and DevOps
- **Docker Compose** — Container orchestration for Qdrant and Ollama
- **Vite proxy** — Development proxy forwarding /api to backend

### Evaluation
- **RAGAS** — Retrieval-Augmented Generation evaluation framework
- **Datasets (HuggingFace)** — Dataset loading for evaluation
- **Torch** — PyTorch backend for cross-encoder model


## Major Challenges and Solutions

### 1. Small LLM Produced Hallucinated Answers

**Challenge:** The local 3B-parameter model frequently hallucinated when given noisy or irrelevant chunks. It fabricated citations or answered from its training data rather than the provided documents.

**Solution:** A three-layer defense system:

- **Layer 1 — Relevance Score Gate:** Filter chunks by Qdrant cosine similarity score with a threshold of 0.35. This drops irrelevant chunks before they reach the LLM.
- **Layer 2 — Cross-Encoder Gate:** After retrieval, a dedicated cross-encoder model scores each chunk against the query. Chunks below 0.5 are discarded. We retrieve 3x the requested top_k before gating to avoid being cutoff by cosine rank alone.
- **Layer 3 — Refusal Pattern Detection:** After generation, regex patterns catch 12+ refusal or avoidance phrases ("I cannot answer", "as a language model", "I'm sorry"). If the answer matches a pattern and contains no inline citations, it is replaced with a clean refusal sentence.

### 2. LLM Refused to Answer When It Should Have

**Challenge:** The original prompt included few-shot examples of refusal behavior, which primed the model to hedge even when the documents contained the answer. The model would output "The provided papers do not directly address..." despite having relevant context.

**Solution:** Removed all few-shot examples from the system prompt. The hedging prefix check was replaced with a citation-gated enforcement. The LLM is instructed to answer forcefully from documents only. Refusal patterns are only triggered when the answer lacks inline `[Document No:]` citations — a legitimate answer with citations passes through regardless of phrasing.

### 3. Raw PDF Text Contained Garbage

**Challenge:** PyMuPDF extracts raw text that includes headers, footers, page numbers, and reference sections. These produced chunks of pure noise that polluted the vector store.

**Solution:** A three-stage cleaning pipeline:
- **Parsing:** Strip short lines, detect repeating headers and footers, remove page numbers
- **Chunking:** Discard References/Bibliography sections entirely, enforce minimum 50-character content length
- **Validation:** Reject chunks where more than 10% of lines match author-reference patterns; log warnings for suspicious chunks

### 4. Slow Sequential Fusion Search

**Challenge:** Fusion search generates 3 query variations and embeds and searches each one sequentially, making retrieval 3x slower than simple search.

**Solution:** Parallelized the embedding and search calls using `asyncio.gather`. All 3 variations are embedded and searched concurrently, achieving the same latency as a single search.

### 5. LLM Call Was the Bottleneck in Agent Mode

**Challenge:** The agent pipeline originally called the LLM in the supervisor node (for intent classification), the critic node (for every query), and the generator node. Each call added 1-3 seconds on a local 3B model.

**Solution:** Two optimizations eliminated 2 out of 3 LLM calls:
- **Keyword supervisor:** Replaced the LLM intent classifier with simple string matching. Zero LLM calls, completes in under 1ms.
- **Skip critic for factual:** The critic node is skipped entirely for factual queries. Since approximately 80% of queries are factual, this saves one LLM call on most requests.

### 6. Duplicate Chunks on Re-ingestion

**Challenge:** Re-ingesting the same paper created duplicate chunks in Qdrant because Python's built-in `hash()` is randomized per process due to `PYTHONHASHSEED`.

**Solution:** Replaced Python `hash()` with a deterministic MD5-based chunk ID: `int(md5("{source}:{chunk_index}").hexdigest()[:16], 16)`. This produces stable, repeatable IDs across runs, so re-ingesting the same paper overwrites existing points instead of duplicating them.

### 7. Blocking Calls in Async Event Loop

**Challenge:** The HuggingFace cross-encoder model runs synchronous PyTorch inference. Calling it from an async FastAPI handler blocked the event loop, causing all concurrent requests to stall.

**Solution:** Wrapped the cross-encoder calls in `asyncio.get_running_loop().run_in_executor()` to run the synchronous inference on a thread pool, freeing the event loop for other requests.


