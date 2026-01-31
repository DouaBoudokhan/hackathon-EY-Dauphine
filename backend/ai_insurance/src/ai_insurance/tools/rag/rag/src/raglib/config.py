from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class OllamaConfig:
    base_url: str = "http://localhost:11434"
    embed_model: str = "bge-m3:latest"
    llm_model: str = "iKhalid/ALLaM:7b"


@dataclass(frozen=True)
class RAGPaths:
    workspace_root: Path

    @property
    def docs_root(self) -> Path:
        return self.workspace_root / "docs_exports_text"

    @property
    def index_dir(self) -> Path:
        return self.workspace_root / "rag" / "indexes"

    @property
    def faiss_index_path(self) -> Path:
        return self.index_dir / "docs.faiss"

    @property
    def meta_path(self) -> Path:
        return self.index_dir / "docs.meta.jsonl"
