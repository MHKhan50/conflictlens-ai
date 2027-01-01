"""Reports from documents: a folder of PDF, Word, text and image files becomes report rows (source, date, url, text).

Text PDFs are read with pypdf; scanned PDFs and images (.png, .jpg) with Tesseract OCR when it is installed
(`brew install tesseract tesseract-lang`, then e.g. --ocr-lang ara+urd+eng). The file name stands in for the source
and the file's date for the report date unless a sidecar <file>.json gives {"source", "date", "url"}.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date
from pathlib import Path
from typing import Dict, List

IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp"}


def ocr(path: Path, lang: str = "eng") -> str:
    if not shutil.which("tesseract"):
        raise RuntimeError("Tesseract is not installed (brew install tesseract tesseract-lang)")
    return subprocess.run(["tesseract", str(path), "-", "-l", lang], capture_output=True, text=True,
                          check=True).stdout


def read_file(path: Path, lang: str = "eng") -> str:
    suf = path.suffix.lower()
    if suf in IMAGES:
        return ocr(path, lang)
    if suf == ".pdf":
        from pypdf import PdfReader
        text = "\n".join(p.extract_text() or "" for p in PdfReader(str(path)).pages)
        if len(text.strip()) < 40 and shutil.which("pdftoppm"):        # a scan: render the pages and OCR them
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                subprocess.run(["pdftoppm", "-r", "200", "-png", str(path), f"{tmp}/p"], check=True)
                text = "\n".join(ocr(p, lang) for p in sorted(Path(tmp).glob("p*.png")))
        return text
    if suf == ".docx":
        from docx import Document
        return "\n".join(p.text for p in Document(str(path)).paragraphs)
    return path.read_text(encoding="utf-8", errors="replace")


def read_folder(folder: Path, lang: str = "eng") -> List[Dict]:
    rows = []
    for f in sorted(Path(folder).iterdir()):
        if f.suffix.lower() not in IMAGES | {".pdf", ".docx", ".txt", ".md"}:
            continue
        meta = {}
        side = f.with_name(f.name + ".json")
        if side.exists():
            meta = json.loads(side.read_text(encoding="utf-8"))
        rows.append({"source": meta.get("source", f.stem), "url": meta.get("url", ""),
                     "date": str(meta.get("date") or date.fromtimestamp(f.stat().st_mtime).isoformat())[:10],
                     "text": read_file(f, lang)})
    return rows
