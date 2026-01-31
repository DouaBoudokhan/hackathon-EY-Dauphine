from __future__ import annotations

import argparse
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from raglib.config import OllamaConfig, RAGPaths
from raglib.indexer import build_index
from raglib.rag import answer_question, retrieve_only


def _paths() -> RAGPaths:
    # repo root is two levels up from rag/cli.py
    root = Path(__file__).resolve().parents[1]
    return RAGPaths(workspace_root=root)


def main() -> int:
    parser = argparse.ArgumentParser(description="RAG pipeline (Ollama + FAISS)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_index = sub.add_parser("index", help="Build FAISS index from docs_exports_text")
    p_index.add_argument("--base-url", default="http://localhost:11434")
    p_index.add_argument("--embed-model", default="bge-m3:latest")
    p_index.add_argument("--max-chars", type=int, default=1200)
    p_index.add_argument("--overlap-chars", type=int, default=200)
    p_index.add_argument("--dry-run", action="store_true")

    p_ask = sub.add_parser("ask", help="Ask a question using the built index")
    p_ask.add_argument("question")
    p_ask.add_argument("--base-url", default="http://localhost:11434")
    p_ask.add_argument("--embed-model", default="bge-m3:latest")
    p_ask.add_argument("--llm-model", default="iKhalid/ALLaM:7b")

    p_dbg = sub.add_parser("debug", help="Print retrieved chunks for a question (no LLM)")
    p_dbg.add_argument("question")
    p_dbg.add_argument("--base-url", default="http://localhost:11434")
    p_dbg.add_argument("--embed-model", default="bge-m3:latest")
    p_dbg.add_argument("--max-chars", type=int, default=700)

    args = parser.parse_args()

    paths = _paths()

    if args.cmd == "index":
        cfg = OllamaConfig(base_url=args.base_url, embed_model=args.embed_model)
        stats = build_index(
            paths=paths,
            ollama=cfg,
            max_chars=args.max_chars,
            overlap_chars=args.overlap_chars,
            dry_run=args.dry_run,
        )
        if args.dry_run:
            print(f"DRY RUN: docs={stats.docs} chunks={stats.chunks}")
        else:
            print(
                f"Indexed docs={stats.docs} chunks={stats.chunks} dim={stats.dim} -> {paths.faiss_index_path}"
            )
        return 0

    if args.cmd == "ask":
        cfg = OllamaConfig(
            base_url=args.base_url,
            embed_model=args.embed_model,
            llm_model=args.llm_model,
        )
        ans = answer_question(
            question=args.question,
            paths=paths,
            ollama=cfg,
        )
        print(ans.text)
        return 0

    if args.cmd == "debug":
        cfg = OllamaConfig(
            base_url=args.base_url,
            embed_model=args.embed_model,
        )
        hits = retrieve_only(
            question=args.question,
            paths=paths,
            ollama=cfg,
        )

        for i, h in enumerate(hits, start=1):
            src = h.chunk.metadata.get("path") or "unknown"
            snippet = (h.chunk.text or "").strip().replace("\r", "")
            if len(snippet) > args.max_chars:
                snippet = snippet[: args.max_chars - 1] + "…"
            print(f"--- Hit {i} | score={h.score:.4f}")
            print(f"source: {src}")
            print(snippet)
            print()
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
