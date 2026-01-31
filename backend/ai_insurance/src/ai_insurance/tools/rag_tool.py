from __future__ import annotations

import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field


class RagRetrieveToolInput(BaseModel):
    query: str = Field(..., description="Question/requête utilisateur (fr/ar) pour recherche RAG.")
    top_k: int = Field(6, ge=1, le=15, description="Nombre de passages à retourner (augmenté pour meilleur contexte).")
    max_chars_each: int = Field(1500, ge=400, le=5000, description="Taille max de chaque extrait (augmentée pour articles juridiques).")
    category_filter: str = Field(
        "",
        description="Filtrer par catégorie: 'automobile', 'cnam', 'general', ou vide pour tout.",
    )
    mode: str = Field(
        "auto",
        description="'auto' (Ollama+FAISS si dispo sinon lexical), 'ollama', ou 'lexical'.",
    )


def _tool_rag_workspace_root() -> Path:
    # This file lives in src/ai_insurance/tools/rag_tool.py
    # The RAG workspace is src/ai_insurance/tools/rag/
    return Path(__file__).resolve().parent / "rag"


def _ensure_raglib_on_sys_path() -> None:
    root = _tool_rag_workspace_root()
    src_dir = root / "rag" / "src"
    if src_dir.exists() and str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))


def _normalize_space(text: str) -> str:
    return " ".join((text or "").split())


def _tokenize(text: str) -> List[str]:
    # Keep Arabic + Latin letters/digits
    text = (text or "").lower()
    tokens = re.findall(r"[\w\u0600-\u06FF]+", text, flags=re.UNICODE)
    # Keep short numeric discriminators like "02" (common in document identifiers).
    out: List[str] = []
    for t in tokens:
        if not t:
            continue
        if t.isdigit():
            if len(t) >= 2:
                out.append(t)
            continue
        if len(t) >= 3:
            out.append(t)
    return out


def _extract_tartib_number(query: str) -> Optional[str]:
    """Extract the Tunisian regulation/order number from Arabic phrasing.

    Examples:
      - "ترتيب عدد 02 لسنة 2025" -> "02"
      - "ترتيب عدد 2 لسنة 2025"  -> "02"
    """
    q = query or ""
    m = re.search(r"ترتيب\s*عدد\s*([0-9]{1,3})", q)
    if not m:
        return None
    num = m.group(1)
    try:
        n = int(num)
    except Exception:
        return None
    # preserve leading zero for common formats
    return f"{n:02d}" if n < 100 else str(n)


def _matches_doc_hint(ch: Dict[str, Any], *, tartib_number: Optional[str]) -> bool:
    if not tartib_number:
        return True
    meta = ch.get("metadata") or {}
    src = str(meta.get("path") or meta.get("source") or "")
    doc_id = str(ch.get("doc_id") or "")
    # We match on the exported folder naming convention, e.g.
    #   2025_ترتيب_عدد_02_لسنة_2025_...
    needle = f"ترتيب_عدد_{tartib_number}"
    if needle in src:
        return True
    if needle in doc_id:
        return True
    return False


def _detect_language(text: str) -> str:
    """Heuristic: return 'ar' if Arabic script dominates, else 'fr'.

    We avoid flipping to Arabic for French questions that merely mention an Arabic title
    like "ترتيب عدد ...".
    """
    s = text or ""
    arabic_chars = len(re.findall(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]", s))
    latin_chars = len(re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ]", s))

    if arabic_chars == 0:
        return "fr"
    if latin_chars == 0:
        return "ar"

    # Arabic must be clearly dominant
    if arabic_chars > latin_chars and arabic_chars >= int(0.6 * (arabic_chars + latin_chars)):
        return "ar"
    return "fr"


@lru_cache(maxsize=1)
def _load_meta_chunks() -> List[Dict[str, Any]]:
    root = _tool_rag_workspace_root()
    meta_path = root / "rag" / "indexes" / "docs.meta.jsonl"
    if not meta_path.exists():
        return []

    chunks: List[Dict[str, Any]] = []
    with meta_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
                # expected keys: chunk_id, doc_id, text, metadata
                if isinstance(d, dict) and d.get("text"):
                    chunks.append(d)
            except Exception:
                continue
    return chunks


def _lexical_retrieve(
    query: str,
    *,
    top_k: int,
    tartib_number: Optional[str] = None,
) -> List[Tuple[float, Dict[str, Any]]]:
    q_tokens = set(_tokenize(query))
    if not q_tokens:
        return []

    out: List[Tuple[float, Dict[str, Any]]] = []
    for ch in _load_meta_chunks():
        if not _matches_doc_hint(ch, tartib_number=tartib_number):
            continue
        text = str(ch.get("text") or "")
        if not text:
            continue
        c_tokens = set(_tokenize(text))
        if not c_tokens:
            continue
        inter = len(q_tokens.intersection(c_tokens))
        if inter <= 0:
            continue
        # simple normalized overlap score
        score = inter / max(1.0, (len(q_tokens) ** 0.5))
        # Small boost when the chunk clearly belongs to the requested 'ترتيب عدد XX'.
        if tartib_number and _matches_doc_hint(ch, tartib_number=tartib_number):
            score *= 1.2
        out.append((float(score), ch))

    out.sort(key=lambda x: x[0], reverse=True)
    return out[:top_k]


def _ollama_faiss_retrieve(
    query: str,
    *,
    top_k: int,
    base_url: str,
    embed_model: str,
) -> List[Tuple[float, Dict[str, Any]]]:
    _ensure_raglib_on_sys_path()

    # Lazy imports so the tool still works even if faiss/httpx aren't installed.
    from raglib.faiss_store import FaissVectorStore  # type: ignore
    from raglib.ollama_client import OllamaClient  # type: ignore

    root = _tool_rag_workspace_root()
    index_path = root / "rag" / "indexes" / "docs.faiss"
    meta_path = root / "rag" / "indexes" / "docs.meta.jsonl"

    store = FaissVectorStore.load(index_path=index_path, meta_path=meta_path)
    client = OllamaClient(base_url=base_url)
    q_emb = client.embed(model=embed_model, text=query)
    hits = store.search(q_emb, top_k=top_k)

    # Convert to dict-like objects compatible with formatting
    out: List[Tuple[float, Dict[str, Any]]] = []
    for h in hits:
        c = h.chunk
        out.append(
            (
                float(h.score),
                {
                    "chunk_id": getattr(c, "chunk_id", ""),
                    "doc_id": getattr(c, "doc_id", ""),
                    "text": getattr(c, "text", ""),
                    "metadata": getattr(c, "metadata", {}) or {},
                },
            )
        )
    return out


def _format_hits(
    hits: List[Tuple[float, Dict[str, Any]]],
    *,
    lang: str,
    mode: str,
    top_k: int,
    max_chars_each: int,
) -> str:
    if not hits:
        if lang == "ar":
            return (
                "RAG: لم يتم العثور على مقاطع ذات صلة في الفهرس المحلي. "
                "جرّب صياغة أدق (مثال: 'الفصل 3 منظومة التجميع الآلي للمعطيات'، 'الحجية القانونية البريد الإلكتروني')."
            )
        return (
            "RAG: aucun passage pertinent trouvé dans l'index local. "
            "Essaie une requête plus précise (ex: 'الفصل 3 منظومة التجميع الآلي للمعطيات', 'الحجية القانونية البريد الإلكتروني')."
        )

    lines: List[str] = []
    if lang == "ar":
        lines.append(f"نتائج_الاسترجاع RAG mode={mode} top_k={top_k}")
    else:
        lines.append(f"RAG_HITS mode={mode} top_k={top_k}")
    for i, (score, ch) in enumerate(hits, start=1):
        meta = ch.get("metadata") or {}
        src = meta.get("path") or meta.get("source") or "unknown"
        text = _normalize_space(str(ch.get("text") or ""))
        if len(text) > max_chars_each:
            text = text[: max_chars_each - 1] + "…"
        if lang == "ar":
            lines.append(f"--- نتيجة {i} | score={score:.4f}")
            lines.append(f"المصدر: {src}")
            lines.append(f"مقتطف: \"{text}\"")
        else:
            lines.append(f"--- Hit {i} | score={score:.4f}")
            lines.append(f"source: {src}")
            lines.append(f"extrait: \"{text}\"")

    if lang == "ar":
        lines.append(
            "\nتعليمات: استعمل هذه المقتطفات فقط كدلائل/إثباتات. "
            "لا تذكر فصلاً/مادة إذا لم تظهر حرفياً داخل المقتطفات."
        )
    else:
        lines.append(
            "\nINSTRUCTIONS: utilise uniquement ces extraits comme preuves. "
            "Ne cite pas de chapitre/article si non présent textuellement dans les extraits."
        )
    return "\n".join(lines)


class RagRetrieveTool(BaseTool):
    name: str = "RAG retrieve (PDF regulations index)"
    description: str = (
        "Recherche dans l'index RAG local (textes réglementaires extraits des PDF/JORT) "
        "et retourne des extraits pertinents avec leur source. "
        "À utiliser pour questions juridiques/réglementaires (chapitres, obligations, responsabilités, délais, sanctions)."
    )
    args_schema: Type[BaseModel] = RagRetrieveToolInput

    def __init__(
        self,
        *,
        ollama_base_url: Optional[str] = None,
        embed_model: Optional[str] = None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self._ollama_base_url = ollama_base_url or ("http://localhost:11434")
        self._embed_model = embed_model or ("bge-m3:latest")

    def _run(self, query: str, top_k: int = 6, max_chars_each: int = 1500, category_filter: str = "", mode: str = "auto") -> str:
        query = (query or "").strip()
        lang = _detect_language(query)
        if not query:
            return "RAG: طلب فارغ." if lang == "ar" else "RAG: requête vide."

        tartib_number = _extract_tartib_number(query)

        root = _tool_rag_workspace_root()
        meta_path = root / "rag" / "indexes" / "docs.meta.jsonl"
        if not meta_path.exists():
            if lang == "ar":
                return (
                    "RAG: الفهرس غير موجود. المتوقع: src/ai_insurance/tools/rag/rag/indexes/docs.meta.jsonl. "
                    "قم أولاً ببناء الفهرس عبر rag/cli.py index."
                )
            return (
                "RAG: index introuvable. Attendu: src/ai_insurance/tools/rag/rag/indexes/docs.meta.jsonl. "
                "Lance d'abord l'indexation via rag/cli.py index."
            )

        chosen_mode = mode.lower().strip()
        if chosen_mode not in {"auto", "ollama", "lexical"}:
            chosen_mode = "auto"

        # Try Ollama+FAISS first (best retrieval quality) unless forced lexical.
        if chosen_mode in {"auto", "ollama"}:
            try:
                hits = _ollama_faiss_retrieve(
                    query,
                    # Overfetch so we can filter by document hint if present.
                    top_k=min(10, max(top_k, top_k * 3)),
                    base_url=self._ollama_base_url,
                    embed_model=self._embed_model,
                )
                if tartib_number:
                    hits = [(s, ch) for (s, ch) in hits if _matches_doc_hint(ch, tartib_number=tartib_number)][:top_k]
                else:
                    hits = hits[:top_k]
                return _format_hits(hits, lang=lang, mode="ollama", top_k=top_k, max_chars_each=max_chars_each)
            except Exception as e:
                if chosen_mode == "ollama":
                    if lang == "ar":
                        return (
                            "RAG: فشل وضع ollama+faiss. "
                            "تأكد أن Ollama يعمل وأن faiss-cpu/httpx مثبّتة. "
                            f"الخطأ: {type(e).__name__}: {e}"
                        )
                    return (
                        "RAG: échec du mode ollama+faiss. "
                        "Vérifie que Ollama tourne et que faiss-cpu/httpx sont installés. "
                        f"Erreur: {type(e).__name__}: {e}"
                    )

        # Fallback lexical (no faiss/ollama required)
        try:
            hits2 = _lexical_retrieve(query, top_k=top_k, tartib_number=tartib_number)
            return _format_hits(hits2, lang=lang, mode="lexical", top_k=top_k, max_chars_each=max_chars_each)
        except Exception as e:
            if lang == "ar":
                return f"RAG: فشل الاسترجاع. الخطأ: {type(e).__name__}: {e}"
            return f"RAG: échec de récupération. Erreur: {type(e).__name__}: {e}"

