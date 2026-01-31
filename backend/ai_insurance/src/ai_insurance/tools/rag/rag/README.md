# RAG (Ollama + FAISS)

This folder contains a minimal RAG pipeline for the extracted regulation text in `docs_exports_text/`.

## Architecture

- `rag/src/raglib/ingest.py`: loads `docs_exports_text/**/README.md`
- `rag/src/raglib/chunking.py`: chunks text with overlap
- `rag/src/raglib/ollama_client.py`: embeddings + chat via Ollama HTTP
- `rag/src/raglib/faiss_store.py`: FAISS index persistence + retrieval
- `rag/src/raglib/indexer.py`: builds the index
- `rag/src/raglib/rag.py`: retrieval + prompt + answer
- `rag/cli.py`: CLI entry for indexing and querying

Index artifacts:
- `rag/indexes/docs.faiss`
- `rag/indexes/docs.meta.jsonl`

## Prereqs

1) Install deps:

- `./.venv/Scripts/python.exe -m pip install -r requirements.txt`

2) Make sure Ollama is running.

3) Pull models:

- `ollama pull bge-m3:latest`
- LLM model: you must have an Ollama model available under the name you pass to `--llm-model`.
  - Default is `iKhalid/ALLaM:7b` because you requested it.
  - If your Ollama model name is different (common), pass it explicitly.

## Build index

Dry-run (no Ollama calls):

- `./.venv/Scripts/python.exe rag/cli.py index --dry-run`

Real index build:

- `./.venv/Scripts/python.exe rag/cli.py index --embed-model bge-m3:latest`

## Ask questions

- `./.venv/Scripts/python.exe rag/cli.py ask "شنوة أهم المبادئ المتعلقة بالممارسات التجارية؟" --llm-model iKhalid/ALLaM:7b`

Notes:
- Answers are constrained to retrieved sources and cite them as `[Source 1]`, `[Source 2]`, ...
- Retrieval uses a fixed `top_k=2`.
- If the LLM model name you have in Ollama differs, change `--llm-model`.
