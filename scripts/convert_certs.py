#!/usr/bin/env python3
"""
Convert PDF, PNG, and JPG certificates in /assets/certificates/ into optimized WebP thumbnails.
Requirements (install locally when converting):
    pip install pillow pymupdf
Usage:
    python3 scripts/convert_certs.py
"""
from pathlib import Path

CERTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "certificates"
MAX_WIDTH = 1200
WEBP_QUALITY = 82


def convert_all() -> None:
    try:
        from PIL import Image
    except ImportError:
        print("Install Pillow first: pip install pillow pymupdf")
        return

    for file_path in sorted(CERTS_DIR.iterdir()):
        suffix = file_path.suffix.lower()
        if suffix not in {".pdf", ".png", ".jpg", ".jpeg"}:
            continue

        out_path = file_path.with_suffix(".webp")
        if suffix == ".pdf":
            try:
                import fitz  # PyMuPDF
            except ImportError:
                print(f"Skipping {file_path.name}: install pymupdf (`pip install pymupdf`) to convert PDFs.")
                continue
            doc = fitz.open(file_path)
            page = doc[0]
            pix = page.get_pixmap(dpi=150)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            doc.close()
        else:
            img = Image.open(file_path).convert("RGB")

        if img.width > MAX_WIDTH:
            ratio = MAX_WIDTH / img.width
            img = img.resize((MAX_WIDTH, int(img.height * ratio)), Image.Resampling.LANCZOS)

        img.save(out_path, "WEBP", quality=WEBP_QUALITY, method=6)
        print(f"Converted {file_path.name} -> {out_path.name}")


if __name__ == "__main__":
    convert_all()
