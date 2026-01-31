import argparse
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory


def _normalize_ws(text: str) -> str:
    text = text.replace("\u200f", "").replace("\u200e", "")
    text = re.sub(r"\s+", " ", text, flags=re.UNICODE).strip()
    return text


def extract_text_with_pymupdf(pdf_path: Path) -> dict:
    import fitz  # PyMuPDF

    doc = fitz.open(pdf_path)
    pages = []
    total_chars = 0

    for page_index in range(len(doc)):
        page = doc.load_page(page_index)
        text = page.get_text("text") or ""
        text = _normalize_ws(text)
        total_chars += len(text)
        pages.append({"page": page_index + 1, "text": text})

    return {
        "method": "pymupdf",
        "total_chars": total_chars,
        "pages": pages,
    }


def extract_text_with_paddleocr(pdf_path: Path, dpi: int = 300) -> dict:
    import fitz  # PyMuPDF
    from paddleocr import PaddleOCR

    # NOTE: Some PaddleOCR builds do not ship Arabic models.
    # If initialization fails, ask the user to switch to EasyOCR.
    try:
        ocr = PaddleOCR(lang="arabic", use_angle_cls=True, show_log=False)
    except ValueError as e:
        raise RuntimeError(
            "PaddleOCR Arabic models are not available in this environment. "
            "Run with `--ocr-engine easyocr` instead. "
            f"(original error: {e})"
        )

    doc = fitz.open(pdf_path)
    pages = []

    for page_index in range(len(doc)):
        page = doc.load_page(page_index)
        # Render page to an RGB image (bytes)
        pix = page.get_pixmap(dpi=dpi)
        img_bytes = pix.tobytes("png")

        result = ocr.ocr(img_bytes, cls=True)
        lines = []

        # result is typically List[List[ [box], (text, score) ]]
        if result and result[0]:
            for entry in result[0]:
                if not entry or len(entry) < 2:
                    continue
                text, score = entry[1]
                text = _normalize_ws(text or "")
                if text:
                    lines.append({"text": text, "score": float(score)})

        page_text = _normalize_ws("\n".join(l["text"] for l in lines))
        pages.append(
            {
                "page": page_index + 1,
                "text": page_text,
                "lines": lines,
            }
        )

    total_chars = sum(len(p["text"]) for p in pages)
    return {
        "method": "paddleocr",
        "dpi": dpi,
        "total_chars": total_chars,
        "pages": pages,
    }


def extract_text_with_tesseract(pdf_path: Path, dpi: int = 300) -> dict:
    import fitz  # PyMuPDF
    from PIL import Image
    import pytesseract

    doc = fitz.open(pdf_path)
    pages = []

    for page_index in range(len(doc)):
        page = doc.load_page(page_index)
        # Using pix.tobytes("png") can be extremely slow on large pages.
        # Convert directly from raw samples instead.
        pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csRGB, alpha=False)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        img.load()

        # Extract text with Tesseract for Arabic+English
        text = pytesseract.image_to_string(img, lang="ara+eng", config="--psm 6")
        text = _normalize_ws(text)
        pages.append({"page": page_index + 1, "text": text})

    total_chars = sum(len(p["text"]) for p in pages)
    return {
        "method": "tesseract",
        "dpi": dpi,
        "total_chars": total_chars,
        "pages": pages,
    }


def extract_text_with_hybrid_tesseract(pdf_path: Path, dpi: int = 300, min_page_chars: int = 20) -> dict:
    """Hybrid extraction: use embedded text per page; OCR only pages that look scanned."""

    import fitz  # PyMuPDF
    from PIL import Image
    import pytesseract

    doc = fitz.open(pdf_path)
    pages = []
    ocr_pages = 0

    for page_index in range(len(doc)):
        page = doc.load_page(page_index)
        embedded = _normalize_ws(page.get_text("text") or "")

        if len(embedded) >= min_page_chars:
            pages.append({"page": page_index + 1, "text": embedded, "source": "embedded"})
            continue

        pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csRGB, alpha=False)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        img.load()

        text = pytesseract.image_to_string(img, lang="ara+eng", config="--psm 6")
        text = _normalize_ws(text)
        pages.append({"page": page_index + 1, "text": text, "source": "tesseract"})
        ocr_pages += 1

    total_chars = sum(len(p.get("text") or "") for p in pages)
    return {
        "method": "hybrid_tesseract",
        "dpi": dpi,
        "min_page_chars": min_page_chars,
        "ocr_pages": ocr_pages,
        "pages": pages,
        "total_chars": total_chars,
    }


def extract_text_with_easyocr(pdf_path: Path, dpi: int = 300) -> dict:
    import fitz  # PyMuPDF
    import numpy as np
    from PIL import Image
    import easyocr

    # EasyOCR supports Arabic via 'ar'
    # Auto-detect GPU: use CUDA if available, otherwise CPU
    import torch
    gpu_available = torch.cuda.is_available()
    reader = easyocr.Reader(["ar", "en"], gpu=gpu_available)

    doc = fitz.open(pdf_path)
    pages = []

    for page_index in range(len(doc)):
        page = doc.load_page(page_index)
        pix = page.get_pixmap(dpi=dpi)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        img_arr = np.array(img)

        result = reader.readtext(img_arr, detail=1)
        lines = []
        for entry in result or []:
            if not entry or len(entry) < 3:
                continue
            _bbox, text, score = entry
            text = _normalize_ws(text or "")
            if text:
                lines.append({"text": text, "score": float(score)})

        page_text = _normalize_ws("\n".join(l["text"] for l in lines))
        pages.append({"page": page_index + 1, "text": page_text, "lines": lines})

    total_chars = sum(len(p["text"]) for p in pages)
    return {
        "method": "easyocr",
        "dpi": dpi,
        "total_chars": total_chars,
        "pages": pages,
    }


def extract_text_with_qari_api(pdf_path: Path, dpi: int = 150, hf_token: str | None = None) -> dict:
    """OCR using the public Hugging Face Space: oddadmix/Qari-Arabic-OCR.

    This sends page images to a third-party hosted model over the network.
    """

    import fitz  # PyMuPDF
    from gradio_client import Client, handle_file
    from gradio_client.exceptions import AppError

    client = Client("oddadmix/Qari-Arabic-OCR", hf_token=hf_token) if hf_token else Client("oddadmix/Qari-Arabic-OCR")

    doc = fitz.open(pdf_path)
    pages = []

    # Gradio client wants a file path or URL; we'll use temporary PNGs.
    with TemporaryDirectory(prefix="qari_ocr_") as tmpdir:
        tmpdir_path = Path(tmpdir)
        for page_index in range(len(doc)):
            page = doc.load_page(page_index)
            pix = page.get_pixmap(dpi=dpi)
            img_path = tmpdir_path / f"page_{page_index + 1}.png"
            img_path.write_bytes(pix.tobytes("png"))

            # The Space exposes two endpoints; use /perform_ocr by default.
            try:
                text = client.predict(image=handle_file(str(img_path)), api_name="/perform_ocr")
            except AppError as e:
                msg = str(e)
                if "exceeded your free GPU quota" in msg.lower():
                    raise RuntimeError(
                        "Qari-Arabic-OCR API quota exceeded on Hugging Face Space. "
                        "Options: (1) run local OCR with `--ocr-engine easyocr`, "
                        "(2) pass a paid/pro HF token via `--hf-token` or env `HF_TOKEN`, "
                        "(3) reduce load with lower DPI like `--dpi 100` and avoid forcing OCR."
                    )
                raise

            text = _normalize_ws(text or "")
            pages.append({"page": page_index + 1, "text": text})

    total_chars = sum(len(p["text"]) for p in pages)
    return {
        "method": "qari_api",
        "dpi": dpi,
        "total_chars": total_chars,
        "pages": pages,
    }


def extract_text_with_qari_transformers(
    pdf_path: Path,
    dpi: int = 200,
    model_id: str = "NAMAA-Space/Qari-OCR-0.1-VL-2B-Instruct",
    device: int = -1,
    max_new_tokens: int = 2048,
) -> dict:
    """OCR using the Qari model via Transformers pipeline."""

    import fitz  # PyMuPDF
    import torch
    from transformers import pipeline

    # Auto-detect device: use CUDA if available and device=-1, otherwise use specified device
    if device == -1 and torch.cuda.is_available():
        device = 0  # Use first GPU
    
    # Simple pipeline as per model card
    pipe = pipeline("image-text-to-text", model=model_id, device=device)

    doc = fitz.open(pdf_path)
    pages = []

    with TemporaryDirectory(prefix="qari_") as tmpdir:
        tmpdir_path = Path(tmpdir)
        
        for page_index in range(len(doc)):
            page = doc.load_page(page_index)
            pix = page.get_pixmap(dpi=dpi)
            img_path = tmpdir_path / f"page_{page_index + 1}.png"
            img_path.write_bytes(pix.tobytes("png"))

            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "image", "url": str(img_path)},
                        {"type": "text", "text": "Extract all Arabic text from this image."}
                    ]
                },
            ]
            
            result = pipe(text=messages)
            text = _normalize_ws(str(result))
            pages.append({"page": page_index + 1, "text": text})

    total_chars = sum(len(p["text"]) for p in pages)
    return {
        "method": "qari_transformers",
        "model_id": model_id,
        "dpi": dpi,
        "total_chars": total_chars,
        "pages": pages,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Extract Arabic text from PDFs. Uses embedded-text extraction first (PyMuPDF), "
            "then falls back to OCR (default: EasyOCR) if the PDF looks scanned."
        )
    )
    parser.add_argument("--in", dest="input_dir", default="pdf_files", help="Folder containing .pdf files")
    parser.add_argument("--out", dest="output_dir", default="extracted_text", help="Output folder")
    parser.add_argument(
        "--min-chars",
        type=int,
        default=80,
        help="If embedded extraction yields fewer than this, run OCR fallback",
    )
    parser.add_argument("--dpi", type=int, default=300, help="DPI for OCR rasterization")
    parser.add_argument(
        "--force-ocr",
        action="store_true",
        help="Always run OCR (slower) even if embedded text exists",
    )
    parser.add_argument(
        "--ocr-engine",
        choices=["tesseract", "easyocr", "qari_transformers", "qari_api", "paddleocr"],
        default="tesseract",
        help="OCR engine to use for scanned PDFs (default: tesseract)",
    )
    parser.add_argument(
        "--qari-model",
        default="NAMAA-Space/Qari-OCR-0.1-VL-2B-Instruct",
        help="Model id to use when --ocr-engine qari_transformers",
    )
    parser.add_argument(
        "--device",
        type=int,
        default=-1,
        help="Transformers device (-1=CPU, 0=first GPU)",
    )
    parser.add_argument(
        "--max-new-tokens",
        type=int,
        default=2048,
        help="Max tokens for qari_transformers generation",
    )
    parser.add_argument(
        "--hf-token",
        default=None,
        help="Optional Hugging Face token (also supports env HF_TOKEN)",
    )
    args = parser.parse_args()

    hf_token = args.hf_token or None
    if hf_token is None:
        # Avoid importing os unless needed
        try:
            import os

            hf_token = os.environ.get("HF_TOKEN")
        except Exception:
            hf_token = None

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    pdfs = sorted(input_dir.glob("*.pdf"))
    if not pdfs:
        print(f"No PDFs found in: {input_dir.resolve()}")
        return 2

    for pdf_path in pdfs:
        print(f"Processing {pdf_path.name}...")
        out_json = output_dir / f"{pdf_path.stem}.json"
        out_txt = output_dir / f"{pdf_path.stem}.txt"

        data = extract_text_with_pymupdf(pdf_path)

        # For Tesseract, do per-page hybrid by default so we don't miss scanned pages in otherwise text PDFs.
        if args.ocr_engine == "tesseract":
            try:
                if args.force_ocr:
                    data = extract_text_with_tesseract(pdf_path, dpi=args.dpi)
                else:
                    min_page_chars = max(20, args.min_chars // 10)
                    data = extract_text_with_hybrid_tesseract(pdf_path, dpi=args.dpi, min_page_chars=min_page_chars)
            except ModuleNotFoundError as e:
                missing = str(e).split("No module named ")[-1].strip("'\"")
                raise SystemExit(
                    "OCR fallback requested, but a dependency is missing. "
                    "For Tesseract: `pip install pytesseract` and install Tesseract-OCR from https://github.com/UB-Mannheim/tesseract/wiki. "
                    "For EasyOCR: `pip install easyocr` (and it will pull its deps). "
                    "For PaddleOCR: `pip install paddleocr paddlepaddle`. "
                    "For Qari API: `pip install gradio_client`. "
                    "For Qari Transformers: `pip install transformers torch pillow`. "
                    f"(missing: {missing})."
                )
            except RuntimeError as e:
                raise SystemExit(str(e))
        else:
            use_ocr = args.force_ocr or data["total_chars"] < args.min_chars

        if args.ocr_engine != "tesseract" and use_ocr:
            try:
                if args.ocr_engine == "paddleocr":
                    data = extract_text_with_paddleocr(pdf_path, dpi=args.dpi)
                elif args.ocr_engine == "paddleocr":
                    data = extract_text_with_paddleocr(pdf_path, dpi=args.dpi)
                elif args.ocr_engine == "qari_transformers":
                    data = extract_text_with_qari_transformers(
                        pdf_path,
                        dpi=args.dpi,
                        model_id=args.qari_model,
                        device=args.device,
                        max_new_tokens=args.max_new_tokens,
                    )
                elif args.ocr_engine == "qari_api":
                    data = extract_text_with_qari_api(pdf_path, dpi=args.dpi, hf_token=hf_token)
                else:
                    data = extract_text_with_easyocr(pdf_path, dpi=args.dpi)
            except ModuleNotFoundError as e:
                missing = str(e).split("No module named ")[-1].strip("'\"")
                raise SystemExit(
                    "OCR fallback requested, but a dependency is missing. "
                    "For Tesseract: `pip install pytesseract` and install Tesseract-OCR from https://github.com/UB-Mannheim/tesseract/wiki. "
                    "For EasyOCR: `pip install easyocr` (and it will pull its deps). "
                    "For PaddleOCR: `pip install paddleocr paddlepaddle`. "
                    "For Qari API: `pip install gradio_client`. "
                    "For Qari Transformers: `pip install transformers torch pillow`. "
                    f"(missing: {missing})."
                )
            except RuntimeError as e:
                raise SystemExit(str(e))

        combined_text = "\n\n".join(p["text"] for p in data["pages"] if p.get("text"))

        out_json.write_text(json.dumps({"pdf": str(pdf_path), **data}, ensure_ascii=False, indent=2), encoding="utf-8")
        out_txt.write_text(combined_text, encoding="utf-8")

        print(f"OK {pdf_path.name} -> {data['method']} ({data['total_chars']} chars)")

    print(f"Done. Outputs in: {output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
