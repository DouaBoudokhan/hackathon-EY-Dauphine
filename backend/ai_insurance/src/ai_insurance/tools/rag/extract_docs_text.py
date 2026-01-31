from __future__ import annotations

import argparse
import base64
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import httpx


def _maybe_load_dotenv() -> None:
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv()
    except Exception:
        pass


def _get_api_key_from_env() -> str:
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        raise SystemExit(
            "Missing MISTRAL_API_KEY. Put it in a .env file or set it in your environment."
        )
    return api_key


@dataclass(frozen=True)
class OCRPage:
    index: int
    markdown: str


def _ocr_pdf_base64_http(
    *,
    pdf_base64: str,
    api_key: str,
    model: str,
    timeout_s: float = 300.0,
) -> List[OCRPage]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    payload = {
        "model": model,
        "document": {
            "type": "document_url",
            "document_url": f"data:application/pdf;base64,{pdf_base64}",
        },
        # User requested text-only export
        "include_image_base64": False,
    }

    with httpx.Client(timeout=timeout_s) as client:
        res = client.post("https://api.mistral.ai/v1/ocr", headers=headers, json=payload)
        res.raise_for_status()
        data: Dict[str, Any] = res.json()

    pages: List[OCRPage] = []
    for i, p in enumerate(data.get("pages") or []):
        pages.append(
            OCRPage(
                index=int(p.get("index", i)),
                markdown=str(p.get("markdown", "")),
            )
        )
    return pages


def _iter_pdfs(root: Path, recurse: bool) -> Iterable[Path]:
    if root.is_file():
        if root.suffix.lower() == ".pdf":
            yield root
        return

    pattern = "**/*.pdf" if recurse else "*.pdf"
    yield from root.glob(pattern)


def _safe_rel(pdf_path: Path, input_root: Path) -> Path:
    if input_root.is_file():
        return Path(pdf_path.name)
    return pdf_path.relative_to(input_root)


def _extract_text_pypdf(pdf_path: Path, max_pages: Optional[int]) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    chunks: list[str] = []

    pages = reader.pages
    if max_pages is not None:
        pages = pages[:max_pages]

    for page in pages:
        try:
            t = page.extract_text() or ""
        except Exception:
            t = ""
        if t:
            chunks.append(t)

    return "\n".join(chunks).strip()


def _token_goodness_ratio(text: str) -> float:
    tokens = [t for t in re.split(r"\s+", text) if t]
    if not tokens:
        return 0.0

    sample = tokens[:600]
    good = 0
    for token in sample:
        if len(token) < 3:
            continue
        alpha = sum(1 for ch in token if ch.isalpha())
        if alpha >= 3 and (alpha / max(1, len(token))) >= 0.6:
            good += 1

    return good / max(1, len(sample))


def _looks_like_real_text(text: str, min_chars: int) -> bool:
    stripped = text.strip()
    compact = "".join(stripped.split())
    if len(compact) < min_chars:
        return False

    printable = sum(1 for ch in stripped if ch.isprintable()) / max(1, len(stripped))
    if printable < 0.97:
        return False

    alnum_ratio = sum(1 for ch in compact if ch.isalnum()) / max(1, len(compact))
    if alnum_ratio < 0.35:
        return False

    good_token_ratio = _token_goodness_ratio(stripped)
    if good_token_ratio < 0.42:
        return False

    letters = sum(1 for ch in compact if unicodedata.category(ch).startswith("L"))
    symbols = sum(1 for ch in compact if unicodedata.category(ch).startswith("S"))
    if letters > 0 and (symbols / letters) > 0.25:
        return False

    return True


@dataclass(frozen=True)
class ExtractResult:
    method: str  # "pdf-text" | "mistral-ocr"
    text: str


def _ocr_with_mistral(pdf_path: Path, model: str, api_key: str) -> str:
    pdf_bytes = pdf_path.read_bytes()
    b64 = base64.b64encode(pdf_bytes).decode("utf-8")
    pages = _ocr_pdf_base64_http(pdf_base64=b64, api_key=api_key, model=model)

    out: list[str] = []
    for page in pages:
        out.append(f"## Page {page.index + 1}\n\n{page.markdown}\n")
    return "\n".join(out).strip()


def extract_best_effort(
    pdf_path: Path,
    *,
    min_chars_for_text_pdf: int,
    max_pages_probe: int,
    model: str,
    api_key: str,
) -> ExtractResult:
    extracted = _extract_text_pypdf(pdf_path, max_pages=max_pages_probe)
    if _looks_like_real_text(extracted, min_chars=min_chars_for_text_pdf):
        return ExtractResult(method="pdf-text", text=extracted)

    ocr_text = _ocr_with_mistral(pdf_path, model=model, api_key=api_key)
    return ExtractResult(method="mistral-ocr", text=ocr_text)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Reads many PDFs from a folder. For normal PDFs it extracts text directly; "
            "for scanned/garbled PDFs it falls back to Mistral OCR. "
            "Writes a README.md per PDF (text only; no images)."
        )
    )
    parser.add_argument("input", help="PDF file or folder containing PDFs")
    parser.add_argument(
        "--output",
        default="docs_exports_text",
        help="Output folder (default: docs_exports_text)",
    )
    parser.add_argument(
        "--recurse",
        action="store_true",
        help="Recurse into subfolders when input is a folder",
    )
    parser.add_argument(
        "--model",
        default="mistral-ocr-latest",
        help="OCR model (default: mistral-ocr-latest)",
    )
    parser.add_argument(
        "--min-chars",
        type=int,
        default=200,
        help="Minimum extracted characters to treat as normal (default: 200)",
    )
    parser.add_argument(
        "--probe-pages",
        type=int,
        default=3,
        help="Pages to probe for embedded text before OCR (default: 3)",
    )

    args = parser.parse_args()

    _maybe_load_dotenv()
    api_key = _get_api_key_from_env()

    input_path = Path(args.input).expanduser().resolve()
    output_root = Path(args.output).expanduser().resolve()

    if not input_path.exists():
        raise SystemExit(f"Input not found: {input_path}")

    pdfs = sorted(_iter_pdfs(input_path, recurse=args.recurse))
    if not pdfs:
        print("No PDFs found.")
        return 0

    for idx, pdf_path in enumerate(pdfs, start=1):
        rel = _safe_rel(pdf_path, input_path)
        out_dir = output_root / rel.with_suffix("")
        out_dir.mkdir(parents=True, exist_ok=True)
        out_readme = out_dir / "README.md"

        result = extract_best_effort(
            pdf_path,
            min_chars_for_text_pdf=args.min_chars,
            max_pages_probe=args.probe_pages,
            model=args.model,
            api_key=api_key,
        )

        header = (
            f"# {pdf_path.stem}\n\n"
            f"- Source: {rel.as_posix()}\n"
            f"- Method: {result.method}\n\n"
        )
        out_readme.write_text(header + result.text + "\n", encoding="utf-8")

        print(f"[{idx}/{len(pdfs)}] {pdf_path} -> {out_readme} ({result.method})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
