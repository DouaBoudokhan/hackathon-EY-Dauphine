from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Iterable, Iterator

from .types import Document


def _sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8", errors="ignore")).hexdigest()


def iter_markdown_readmes(docs_root: Path) -> Iterator[Path]:
    yield from docs_root.glob("**/README.md")


def load_documents_from_readmes(docs_root: Path) -> Iterable[Document]:
    for readme in sorted(iter_markdown_readmes(docs_root)):
        text = readme.read_text(encoding="utf-8", errors="ignore")
        doc_id = _sha1(str(readme.resolve()))
        yield Document(
            doc_id=doc_id,
            text=text,
            metadata={
                "path": str(readme.as_posix()),
                "filename": readme.name,
            },
        )
