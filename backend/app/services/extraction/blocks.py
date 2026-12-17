"""
Structure-preserving document reader.

Turns a course plan (DOCX, PDF, TXT, DOC) into an ordered list of typed blocks
(heading, paragraph, list_item, table) with positions, so that later stages can
reason about sections and table cells instead of one flattened string.
"""
from __future__ import annotations

import logging
import re
import zipfile
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = "{%s}" % W_NS


@dataclass
class Cell:
    paragraphs: List[str]
    span: int = 1
    merged_continue: bool = False  # vertically merged continuation cell

    @property
    def text(self) -> str:
        return "\n".join(p for p in self.paragraphs if p.strip())


@dataclass
class Block:
    type: str  # heading | paragraph | list_item | table
    text: str = ""
    rows: List[List[Cell]] = field(default_factory=list)
    position: int = 0
    page: Optional[int] = None
    table_index: Optional[int] = None
    style: str = ""
    section: str = "other"
    section_heading: str = ""

    def location(self) -> str:
        parts = []
        if self.page:
            parts.append(f"page {self.page}")
        if self.type == "table" and self.table_index is not None:
            parts.append(f"table {self.table_index}")
        else:
            parts.append(f"block {self.position}")
        return ", ".join(parts)

    def row_texts(self) -> List[List[str]]:
        return [[c.text for c in r] for r in self.rows]

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "type": self.type,
            "position": self.position,
            "page": self.page,
            "table_index": self.table_index,
            "section": self.section,
            "section_heading": self.section_heading,
        }
        if self.type == "table":
            d["rows"] = self.row_texts()
        else:
            d["text"] = self.text
        return d


def _norm_space(s: str) -> str:
    s = s.replace("\u00a0", " ").replace("\u2019", "'").replace("\u2018", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"[ \t]+", " ", s).strip()


# --------------------------------------------------------------------------
# Heading heuristics shared by all formats
# --------------------------------------------------------------------------
_HEADING_NUM = re.compile(r"^\s*(\d{1,2}(\.\d{1,2})?|[a-h]|[ivx]{1,4})[\.\)]?\s+[A-Za-z]")


def looks_like_heading(text: str, style: str = "", bold: bool = False) -> bool:
    t = text.strip()
    if not t or len(t) > 100:
        return False
    if style.lower().startswith("heading") or style.lower() == "title":
        return True
    letters = [c for c in t if c.isalpha()]
    upper_ratio = (sum(1 for c in letters if c.isupper()) / len(letters)) if letters else 0
    words = t.split()
    if t.endswith(":") and len(words) <= 9:
        return True
    if upper_ratio > 0.85 and len(letters) >= 4 and len(words) <= 12:
        return True
    if bold and len(words) <= 10:
        return True
    if _HEADING_NUM.match(t) and len(words) <= 8 and not t.endswith("."):
        return True
    return False


# --------------------------------------------------------------------------
# DOCX
# --------------------------------------------------------------------------
def _p_text(p) -> str:
    parts = []
    for node in p.iter():
        if node.tag == W + "t" and node.text:
            parts.append(node.text)
        elif node.tag == W + "tab":
            parts.append(" ")
        elif node.tag in (W + "br", W + "cr"):
            parts.append("\n")
    return _norm_space("".join(parts)) if "\n" not in "".join(parts) else "\n".join(
        _norm_space(x) for x in "".join(parts).split("\n")
    )


def _p_style(p) -> str:
    ps = p.find(W + "pPr/" + W + "pStyle")
    return ps.get(W + "val") if ps is not None else ""


def _p_is_list(p) -> bool:
    return p.find(W + "pPr/" + W + "numPr") is not None


def _p_all_bold(p) -> bool:
    runs = [r for r in p.findall(W + "r") if "".join(t.text or "" for t in r.iter(W + "t")).strip()]
    if not runs:
        return False
    for r in runs:
        b = r.find(W + "rPr/" + W + "b")
        if b is None or b.get(W + "val") in ("0", "false"):
            return False
    return True


def _read_docx_table(tbl) -> List[List[Cell]]:
    rows: List[List[Cell]] = []
    for tr in tbl.findall(W + "tr"):
        cells: List[Cell] = []
        for tc in tr.findall(W + "tc"):
            paras = []
            for child in tc:
                if child.tag == W + "p":
                    t = _p_text(child)
                    if t:
                        paras.extend([x for x in t.split("\n") if x.strip()])
                elif child.tag == W + "tbl":  # nested table: flatten to lines
                    for nr in _read_docx_table(child):
                        line = " | ".join(c.text for c in nr if c.text)
                        if line:
                            paras.append(line)
            span_el = tc.find(W + "tcPr/" + W + "gridSpan")
            vm_el = tc.find(W + "tcPr/" + W + "vMerge")
            span = int(span_el.get(W + "val", "1")) if span_el is not None else 1
            cont = vm_el is not None and vm_el.get(W + "val") in (None, "continue")
            cells.append(Cell(paragraphs=paras, span=span, merged_continue=cont))
        rows.append(cells)
    return rows


def read_docx(path: str) -> List[Block]:
    blocks: List[Block] = []
    with zipfile.ZipFile(path) as z:
        from xml.etree import ElementTree as ET
        root = ET.fromstring(z.read("word/document.xml"))
        header_texts: List[str] = []
        for name in sorted(n for n in z.namelist() if re.match(r"word/header\d*\.xml", n)):
            try:
                h = ET.fromstring(z.read(name))
                for p in h.iter(W + "p"):
                    t = _p_text(p)
                    if t and t not in header_texts:
                        header_texts.append(t)
            except Exception:  # pragma: no cover - corrupt header is not fatal
                continue
    pos = 0
    for t in header_texts:
        blocks.append(Block(type="paragraph", text=t, position=pos, style="page-header"))
        pos += 1
    body = root.find(W + "body")
    t_idx = 0
    for el in list(body):
        if el.tag == W + "p":
            text = _p_text(el)
            if not text.strip():
                continue
            style = _p_style(el)
            for line in [x for x in text.split("\n") if x.strip()]:
                if looks_like_heading(line, style, _p_all_bold(el)):
                    btype = "heading"
                elif _p_is_list(el):
                    btype = "list_item"
                else:
                    btype = "paragraph"
                blocks.append(Block(type=btype, text=line, position=pos, style=style))
                pos += 1
        elif el.tag == W + "tbl":
            t_idx += 1
            rows = _read_docx_table(el)
            if rows:
                blocks.append(Block(type="table", rows=rows, position=pos, table_index=t_idx))
                pos += 1
        elif el.tag == W + "sdt":  # content controls: read their paragraphs
            for p in el.iter(W + "p"):
                t = _p_text(p)
                if t.strip():
                    blocks.append(Block(type="paragraph", text=t, position=pos))
                    pos += 1
    return blocks


# --------------------------------------------------------------------------
# PDF (PyMuPDF) with OCR fallback
# --------------------------------------------------------------------------
def read_pdf(path: str) -> (List[Block], bool):
    import fitz  # PyMuPDF

    blocks: List[Block] = []
    used_ocr = False
    pos = 0
    t_idx = 0
    prev_table = None
    doc = fitz.open(path)
    try:
        for pno, page in enumerate(doc, 1):
            table_rects = []
            try:
                tabs = page.find_tables()
                found = sorted(tabs.tables, key=lambda t: t.bbox[1])
                # A table continued from the previous page but too short for the detector (one row)
                # is rebuilt from the page's ruling lines and the previous table's columns.
                cont = _continuation_rows(page, fitz, prev_table, [fitz.Rect(t.bbox) for t in found])
                if cont:
                    rows, rect = cont
                    t_idx += 1
                    table_rects.append((rect, Block(type="table", rows=rows, page=pno, table_index=t_idx)))
                for tab in found:
                    rows = _table_rows(page, fitz, tab)
                    if not rows or (len(rows) < 2 and not _continues(prev_table, tab, rows)):
                        continue
                    if _continues(prev_table, tab, rows) and pno == prev_table["page"] + 1:
                        rows = [list(prev_table["header"])] + rows      # header-less continuation
                    t_idx += 1
                    table_rects.append((fitz.Rect(tab.bbox), Block(type="table", rows=rows, page=pno, table_index=t_idx)))
                    prev_table = {"page": pno, "cols": _col_bounds(tab), "x0": tab.bbox[0], "x1": tab.bbox[2],
                                  "ncols": len(rows[0]), "header": rows[0], "bottom": tab.bbox[3], "page_h": page.rect.height}
            except Exception as e:  # find_tables is best effort
                logger.debug("PDF table detection failed on page %s: %s", pno, e)

            raw_blocks = page.get_text("blocks")
            page_items = []
            for b in raw_blocks:
                x0, y0, x1, y1, text = b[0], b[1], b[2], b[3], b[4]
                r = fitz.Rect(x0, y0, x1, y1)
                if any(tr.intersects(r) and (tr & r).get_area() > 0.5 * max(r.get_area(), 1) for tr, _ in table_rects):
                    continue
                page_items.append((y0, "text", text))
            for tr, tb in table_rects:
                page_items.append((tr.y0, "table", tb))
            page_items.sort(key=lambda x: x[0])

            if not page_items or sum(len(str(x[2])) for x in page_items if x[1] == "text") < 20 and not table_rects:
                ocr_text = _ocr_page(page)
                if ocr_text:
                    used_ocr = True
                    for line in ocr_text.split("\n"):
                        line = _norm_space(line)
                        if line:
                            blocks.append(Block(type="heading" if looks_like_heading(line) else "paragraph", text=line, position=pos, page=pno))
                            pos += 1
                continue

            for _, kind, payload in page_items:
                if kind == "table":
                    payload.position = pos
                    blocks.append(payload)
                    pos += 1
                else:
                    for line in str(payload).split("\n"):
                        line = _norm_space(line)
                        if not line:
                            continue
                        blocks.append(Block(type="heading" if looks_like_heading(line) else "paragraph", text=line, position=pos, page=pno))
                        pos += 1
    finally:
        doc.close()
    return blocks, used_ocr


def _cell_paragraphs(raw: str) -> List[str]:
    """PDF cell text -> paragraphs. A PDF wraps long text at the cell edge; those line breaks are
    not structure. A new paragraph starts after a blank line, at an indented line, after a line
    ending in a full stop, or after a line ending in two or more spaces (end of a typed paragraph)."""
    paras: List[str] = []
    cur = ""
    cur_raw = ""
    for line in (raw or "").split("\n"):
        if not line.strip():
            if cur:
                paras.append(cur)
                cur = ""
            continue
        starts_new = bool(cur) and (line[:1] in (" ", "\t") or re.search(r"[.;]\s*$", cur_raw) or re.search(r"\S\s{2,}$", cur_raw))
        if starts_new:
            paras.append(cur)
            cur = ""
        piece = _norm_space(line)
        if cur and cur.endswith("-") and not cur.endswith(" -"):
            cur = cur + piece            # hyphenated word split across lines
        else:
            cur = (cur + " " + piece).strip()
        cur_raw = line
    if cur:
        paras.append(cur)
    return [re.sub(r"\s+([,.;:])", r"\1", p) for p in paras if p.strip()]


def _bold_breaks(page, rect, raw: str) -> str:
    """Bold text inside a cell is structure, not wrapping: a module title printed in bold on its own
    line ("Introduction to Artificial Intelligence") ends its paragraph, and a line that opens with a
    bold heading ("Blind Searching: ...") starts a new one. Blank lines are inserted at those points."""
    try:
        lines = []
        for b in page.get_text("dict", clip=rect).get("blocks", []):
            for ln in b.get("lines", []):
                spans = [sp for sp in ln.get("spans", []) if sp.get("text", "").strip()]
                if not spans:
                    continue
                bold = [bool(sp.get("flags", 0) & 16) or "bold" in sp.get("font", "").lower() for sp in spans]
                lines.append((_norm_space("".join(sp["text"] for sp in spans)), all(bold), bold[0] and not all(bold)))
    except Exception:
        return raw
    if not any(full for _, full, _ in lines) or all(full for _, full, _ in lines):
        return raw                       # no bold, or all bold (a header cell): nothing to learn
    after, before = set(), set()
    for i, (text, full, lead) in enumerate(lines):
        nxt_full = lines[i + 1][1] if i + 1 < len(lines) else False
        if full and i + 1 < len(lines) and not nxt_full:
            after.add(text)              # last line of a bold title
        if lead or (full and i > 0 and not lines[i - 1][1]):
            before.add(text)             # a bold heading starts a new paragraph
    out = []
    for line in raw.split("\n"):
        key = _norm_space(line)
        if key in before and out and out[-1].strip():
            out.append("")
        out.append(line)
        if key in after:
            out.append("")
    return "\n".join(out)


def _table_rows(page, fitz, tab) -> List[List["Cell"]]:
    """Cell text read from each cell's own area (keeps the spaces that Table.extract() can drop)."""
    rows = []
    for row in tab.rows:
        cells = []
        for cb in row.cells:
            if cb is None:
                cells.append(Cell(paragraphs=[], merged_continue=True))
                continue
            raw = page.get_text("text", clip=fitz.Rect(cb))
            raw = _bold_breaks(page, fitz.Rect(cb), raw)
            cells.append(Cell(paragraphs=_cell_paragraphs(raw)))
        rows.append(cells)
    return rows


def _col_bounds(tab) -> List[tuple]:
    best = max(tab.rows, key=lambda r: sum(1 for c in r.cells if c is not None))
    return [(c[0], c[2]) for c in best.cells if c is not None]


def _looks_like_header(cells) -> bool:
    first = cells[0].text.strip() if cells else ""
    return not re.fullmatch(r"\(?\d{1,3}[.)]?|[ivx]{1,4}[.)]?", first, re.I) and bool(re.search(r"[A-Za-z]{3,}", " ".join(c.text for c in cells)))


def _continues(prev, tab, rows) -> bool:
    """True when `tab` carries on the table that ended the previous page (same columns, no header)."""
    if not prev or not rows:
        return False
    same_x = abs(prev["x0"] - tab.bbox[0]) < 15 and abs(prev["x1"] - tab.bbox[2]) < 15
    return same_x and len(rows[0]) == prev["ncols"] and not _looks_like_header(rows[0]) and \
        _looks_like_header(prev["header"])


def _continuation_rows(page, fitz, prev, found_rects):
    """Rebuild a one-row continuation at the top of a page from horizontal ruling lines spanning the
    previous table's width, splitting cells at the previous table's column bounds."""
    if not prev or prev["page"] != page.number or prev["bottom"] < prev["page_h"] * 0.7:
        return None   # only a table that ran to the bottom of the immediately previous page
    x0, x1 = prev["x0"], prev["x1"]
    ys = {}
    try:
        for d in page.get_drawings():
            r = d["rect"]
            if r.height <= 2.5 and r.x1 > x0 - 5 and r.x0 < x1 + 5:
                key = round(r.y0)
                ys[key] = ys.get(key, 0) + min(r.x1, x1) - max(r.x0, x0)
    except Exception:
        return None
    width = x1 - x0
    rules = sorted(y for y, w in ys.items() if w >= 0.8 * width)
    merged = []
    for y in rules:
        if not merged or y - merged[-1] > 4:
            merged.append(y)
    first_found = min((r.y0 for r in found_rects), default=page.rect.height)
    rows, top, bottom = [], None, None
    for a, b in zip(merged, merged[1:]):
        if b > first_found + 2 or b - a < 12:
            continue
        cells = []
        for cx0, cx1 in prev["cols"]:
            raw = page.get_text("text", clip=fitz.Rect(cx0, a, cx1, b))
            cells.append(Cell(paragraphs=_cell_paragraphs(raw)))
        if any(c.text for c in cells) and not _looks_like_header(cells):
            rows.append(cells)
            top = a if top is None else top
            bottom = b
    if not rows:
        return None
    return [list(prev["header"])] + rows, fitz.Rect(x0, top, x1, bottom)


def _ocr_page(page) -> str:
    """OCR fallback chain for a scanned page: Tesseract if installed, then RapidOCR (pip, no system install)."""
    import io
    import os
    try:
        pix = page.get_pixmap(dpi=200)
        png = pix.tobytes("png")
    except Exception as e:
        logger.warning("Could not render page for OCR: %s", e)
        return ""
    # 1. Tesseract
    try:
        import shutil
        import pytesseract
        from PIL import Image
        cmd = shutil.which("tesseract") or next((c for c in (r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                                                             r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe") if os.path.exists(c)), None)
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd
            text = pytesseract.image_to_string(Image.open(io.BytesIO(png)))
            if text.strip():
                return text
    except Exception as e:
        logger.info("Tesseract OCR unavailable: %s", e)
    # 2. RapidOCR (onnxruntime, pure pip install)
    try:
        from rapidocr_onnxruntime import RapidOCR
        global _RAPID
        try:
            _RAPID
        except NameError:
            _RAPID = RapidOCR()
        result, _ = _RAPID(png)
        if result:
            # result rows: [box, text, score]; group into lines by vertical position
            rows = sorted(((r[0][0][1], r[0][0][0], r[1]) for r in result), key=lambda x: (round(x[0] / 12), x[1]))
            lines, cur_y, cur = [], None, []
            for y, x, t in rows:
                if cur_y is not None and abs(y - cur_y) > 12:
                    lines.append(" ".join(cur))
                    cur = []
                cur_y = y if not cur else cur_y
                cur.append(t)
            if cur:
                lines.append(" ".join(cur))
            return "\n".join(lines)
    except Exception as e:
        logger.info("RapidOCR unavailable: %s", e)
    logger.warning("No OCR engine could read this scanned page")
    return ""


# --------------------------------------------------------------------------
# Plain text (and DOC converted to text)
# --------------------------------------------------------------------------
def read_text(text: str) -> List[Block]:
    blocks: List[Block] = []
    pos = 0
    lines = [l.rstrip() for l in text.replace("\r\n", "\n").split("\n")]
    i = 0
    t_idx = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        # pipe or tab separated tables
        if line.count("|") >= 1 or line.count("\t") >= 1:
            sep = "|" if line.count("|") >= 1 else "\t"
            rows = []
            while i < len(lines) and lines[i].strip() and lines[i].count(sep) >= 1:
                raw = lines[i].strip().strip("|") if sep == "|" else lines[i]
                if re.fullmatch(r"[\s|:\-+]+", raw):
                    i += 1
                    continue
                rows.append([Cell(paragraphs=[_norm_space(c)] if c.strip() else []) for c in raw.split(sep)])
                i += 1
            if len(rows) >= 2:
                t_idx += 1
                blocks.append(Block(type="table", rows=rows, position=pos, table_index=t_idx))
                pos += 1
                continue
            for r in rows:
                txt = " ".join(c.text for c in r)
                blocks.append(Block(type="paragraph", text=txt, position=pos))
                pos += 1
            continue
        clean = _norm_space(line)
        if re.match(r"^\s*([•\-\*\u2022]|\d+[\.\)])\s+", line) and not looks_like_heading(clean):
            btype = "list_item"
        else:
            btype = "heading" if looks_like_heading(clean) else "paragraph"
        blocks.append(Block(type=btype, text=clean, position=pos))
        pos += 1
        i += 1
    return blocks


def read_document(path: str, filename: str = "") -> (List[Block], bool):
    """Returns (blocks, used_ocr). Raises on unreadable files."""
    ext = Path(filename or path).suffix.lower()
    if ext == ".docx":
        return read_docx(path), False
    if ext == ".pdf":
        return read_pdf(path)
    if ext in (".txt", ".md"):
        raw = Path(path).read_bytes()
        for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
            try:
                return read_text(raw.decode(enc)), False
            except Exception:
                continue
        return read_text(raw.decode("utf-8", errors="ignore")), False
    if ext == ".doc":
        from app.services.doc_parser import extract_text_from_doc
        return read_text(extract_text_from_doc(path)), False
    raise ValueError(f"Unsupported format for structured reading: {ext}")
