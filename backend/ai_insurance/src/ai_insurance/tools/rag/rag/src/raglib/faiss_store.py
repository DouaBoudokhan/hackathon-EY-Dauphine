from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Iterable, List, Tuple

import numpy as np

from .types import Chunk, RetrievedChunk


class FaissVectorStore:
    def __init__(self, *, dim: int):
        self.dim = dim
        self._index = None
        self._chunks: List[Chunk] = []

    @staticmethod
    def _normalize(v: np.ndarray) -> np.ndarray:
        n = np.linalg.norm(v, axis=1, keepdims=True)
        n[n == 0] = 1.0
        return v / n

    def build(self, embeddings: np.ndarray, chunks: List[Chunk]) -> None:
        if embeddings.ndim != 2 or embeddings.shape[1] != self.dim:
            raise ValueError(f"Expected embeddings shape (N,{self.dim})")
        if len(chunks) != embeddings.shape[0]:
            raise ValueError("chunks and embeddings length mismatch")

        import faiss  # type: ignore

        vectors = self._normalize(embeddings.astype(np.float32, copy=False))
        index = faiss.IndexFlatIP(self.dim)
        index.add(vectors)
        self._index = index
        self._chunks = chunks

    def search(self, query_embedding: List[float], *, top_k: int = 5) -> List[RetrievedChunk]:
        if self._index is None:
            raise RuntimeError("Index not built or loaded")

        q = np.array([query_embedding], dtype=np.float32)
        q = self._normalize(q)

        scores, ids = self._index.search(q, top_k)
        out: List[RetrievedChunk] = []
        for score, idx in zip(scores[0].tolist(), ids[0].tolist()):
            if idx < 0 or idx >= len(self._chunks):
                continue
            out.append(RetrievedChunk(chunk=self._chunks[idx], score=float(score)))
        return out

    def save(self, *, index_path: Path, meta_path: Path) -> None:
        if self._index is None:
            raise RuntimeError("Index not built")

        import faiss  # type: ignore

        index_path.parent.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._index, str(index_path))

        with meta_path.open("w", encoding="utf-8") as f:
            for c in self._chunks:
                f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")

    @classmethod
    def load(cls, *, index_path: Path, meta_path: Path) -> "FaissVectorStore":
        import faiss  # type: ignore

        index = faiss.read_index(str(index_path))
        dim = index.d
        store = cls(dim=dim)
        store._index = index

        chunks: List[Chunk] = []
        with meta_path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                chunks.append(Chunk(**d))
        store._chunks = chunks
        return store


def to_numpy(vectors: Iterable[List[float]]) -> Tuple[np.ndarray, int]:
    vecs = [np.array(v, dtype=np.float32) for v in vectors]
    if not vecs:
        raise ValueError("No vectors")
    dim = int(vecs[0].shape[0])
    mat = np.stack(vecs, axis=0)
    return mat, dim
