"""Scanned (image-only) PDF: OCR fallback chain, or a clear message when no engine is available."""
import importlib.util
from pathlib import Path

import pytest

from app.services.doc_parser import DocumentProcessingError
from app.services.extraction import blocks as B
from app.services.extraction.adapter import parse_course_plan_document


def _image_only_pdf(tmp_path: Path) -> Path:
    import fitz
    src = fitz.open()
    page = src.new_page()
    y = 60
    for line in ["COURSE OUTCOMES:", "CO1: Describe the basic data structures and their operations.",
                 "CO2: Apply sorting and searching algorithms to solve problems.", "", "COURSE CONTENT:",
                 "Module 1: Linear Data Structures", "Arrays; Linked Lists; Stacks and Queues",
                 "Module 2: Sorting and Searching", "Merge sort; Quick sort; Binary search"]:
        page.insert_text((50, y), line, fontsize=12)
        y += 22
    out = fitz.open()
    pix = page.get_pixmap(dpi=200)  # render to pixels: the result has no text layer
    p = out.new_page(width=page.rect.width, height=page.rect.height)
    p.insert_image(p.rect, pixmap=pix)
    path = tmp_path / "scanned.pdf"
    out.save(path)
    assert not fitz.open(path)[0].get_text().strip(), "fixture must be image-only"
    return path


def test_no_ocr_engine_gives_clear_message(tmp_path, monkeypatch):
    pdf = _image_only_pdf(tmp_path)
    monkeypatch.setattr(B, "_ocr_page", lambda page: "")
    import app.services.doc_parser as dp
    monkeypatch.setattr(dp, "extract_text_from_pdf", lambda path: ("", True), raising=False)
    with pytest.raises(DocumentProcessingError) as e:
        parse_course_plan_document(str(pdf), "scanned.pdf")
    assert "could not be read" in str(e.value) and "Tesseract" in str(e.value)


@pytest.mark.skipif(importlib.util.find_spec("rapidocr_onnxruntime") is None, reason="RapidOCR not installed")
def test_rapidocr_reads_image_only_pdf(tmp_path):
    pdf = _image_only_pdf(tmp_path)
    blocks, used_ocr = B.read_pdf(str(pdf))
    text = " ".join(b.text for b in blocks if b.text).lower()
    assert used_ocr and "linear data structures" in text and "co1" in text
