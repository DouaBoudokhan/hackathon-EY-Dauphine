from __future__ import annotations

import hashlib
from typing import Iterable, Iterator, List

from .types import Chunk, Document


def _sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8", errors="ignore")).hexdigest()


def _split_paragraphs(text: str) -> List[str]:
    paras = [p.strip() for p in text.split("\n\n")]
    return [p for p in paras if p]


def chunk_documents(
    docs: Iterable[Document],
    *,
    max_chars: int = 1200,
    overlap_chars: int = 200,
) -> Iterator[Chunk]:
    if overlap_chars >= max_chars:
        raise ValueError("overlap_chars must be < max_chars")

    for doc in docs:
        paras = _split_paragraphs(doc.text)
        current: List[str] = []
        current_len = 0
        chunk_index = 0

        def flush() -> Iterator[Chunk]:
            nonlocal current, current_len, chunk_index
            if not current:
                return iter(())

            chunk_text = "\n\n".join(current).strip()
            chunk_id = _sha1(f"{doc.doc_id}:{chunk_index}:{chunk_text[:200]}")
            c = Chunk(
                chunk_id=chunk_id,
                doc_id=doc.doc_id,
                text=chunk_text,
                metadata={
                    **doc.metadata,
                    "chunk_index": chunk_index,
                },
            )

            chunk_index += 1
            if overlap_chars > 0:
                tail = chunk_text[-overlap_chars:]
                current = [tail]
                current_len = len(tail)
            else:
                current = []
                current_len = 0

            return iter((c,))

        for para in paras:
            para_len = len(para)

            if para_len > max_chars:
                for i in range(0, para_len, max_chars - overlap_chars):
                    piece = para[i : i + max_chars]
                    piece_id = _sha1(f"{doc.doc_id}:{chunk_index}:{piece[:200]}")
                    yield Chunk(
                        chunk_id=piece_id,
                        doc_id=doc.doc_id,
                        text=piece,
                        metadata={
                            **doc.metadata,
                            "chunk_index": chunk_index,
                        },
                    )
                    chunk_index += 1
                continue

            if current_len + (2 if current else 0) + para_len <= max_chars:
                if current:
                    current.append(para)
                    current_len += 2 + para_len
                else:
                    current = [para]
                    current_len = para_len
            else:
                yield from flush()
                current = [para]
                current_len = para_len

        yield from flush()
