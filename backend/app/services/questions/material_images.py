"""
Figures from the faculty's uploaded course material.

The diagrams inside uploaded slides, notes and documents (PDF, PPTX, DOCX) are taken out once per file and
kept with a caption: the slide title, or the heading / line just above the picture. A question can then show
the faculty's own figure ("The figure shows ...") instead of a generic drawn one.

Only figures that look like diagrams are kept: logos and template art (the same picture on several pages),
photographs (little white background), icons and thin banners are dropped. Each figure is stored as a small
SVG that embeds the image, because the review page, the PDF and the DOCX export all draw a question's figure
from its SVG.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from app.config import UPLOAD_DIR

logger = logging.getLogger(__name__)

_CACHE_DIR = Path(UPLOAD_DIR) / ".material_images"
_MEM: Dict[str, List["MaterialImage"]] = {}
MAX_PER_FILE = 40
MIN_W, MIN_H = 220, 140          # smaller pictures are icons and bullets
MAX_SIDE = 760                   # stored size (keeps the paper and the database small)
_GENERIC = re.compile(r"^(slide|page|figure|fig|image|picture|diagram|example|contents?|agenda|outline|summary|"
                      r"thank you|questions?|references?|introduction|overview|module|unit|chapter|lecture|session)\b"
                      r"[\s\d:.\-]*$", re.I)


@dataclass
class MaterialImage:
    caption: str
    width: int
    height: int
    b64: str                      # JPEG, base64
    key: str                      # content hash, used to show each figure once per paper

    def svg(self) -> str:
        w, h = self.width, self.height
        href = f"data:image/jpeg;base64,{self.b64}"
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                f'viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
                f'<image x="0" y="0" width="{w}" height="{h}" href="{href}" xlink:href="{href}"/></svg>')


_SENTENCE_START = re.compile(r"^(consider|let|suppose|given|assume|if|when|where|which|that|this|these|it|we|you|for|in|on|"
                             r"to|and|or|but|so|as|e\.g|i\.e|example)\b", re.I)


def _clean_caption(text: str) -> str:
    """A figure caption fit to name the figure in a question: a heading or slide title of 2 to 9 words,
    not a sentence fragment, a data line or PDF debris. '' when the text is not such a heading."""
    t = re.sub(r"[-]", " ", text or "")                       # private-use bullet glyphs
    t = re.sub(r"\s+", " ", t).strip(" .:-–—\t•▪●◦\"'")
    t = re.sub(r"^\s*(fig(?:ure)?\.?\s*\d+(?:[.\-]\d+)*\s*[:.)\-]?\s*)", "", t, flags=re.I)
    t = re.sub(r"^\s*\d+(?:\.\d+)*\.?\s+", "", t)
    if not t or _GENERIC.match(t) or len(t) < 4:
        return ""
    words = t.split()
    if not 2 <= len(words) <= 9 or not t[:1].isupper():
        return ""                                   # one word, a long line, or a wrapped sentence (lower-case start)
    if _SENTENCE_START.match(t) or t.endswith((",", ";")) or t.count(",") >= 2:
        return ""
    if re.match(r"^(based|using|showing|shown|given|starting|results?|prof\.?|dr\.?|mr\.?|ms\.?)\b", t, re.I):
        return ""                                   # "Based on all the possible ...", "Results: webpages", a person's name
    if re.search(r"\b(of|from|to|with|and|or|the|a|an|in|on|for|by|at|into|than|that|which)$", t, re.I):
        return ""                                   # a line cut in the middle of a sentence
    if re.search(r"\b(numerical|example|exercise|question|problem|solution|answer|quiz|assignment|activity|results?)\b", t, re.I):
        return ""                                   # a worked example's picture is not a figure to explain
    if len(words) >= 6 and sum(w[:1].isupper() for w in words) <= 1:
        return ""                                   # a long plain sentence, not a heading
    if re.search(r"https?://|www\.|@|©|=|\(\s*\d", t) or sum(ch.isdigit() for ch in t) > 3:
        return ""                                   # links, formulas and data ("(1,2), (2,6)")
    letters = sum(ch.isalpha() for ch in t)
    if letters < 0.75 * len(t.replace(" ", "")):
        return ""
    return t


def _looks_like_diagram(img) -> bool:
    """Diagrams and charts sit on a light background with a few colours; photographs do not."""
    small = img.convert("RGB").resize((96, 96))
    px = list(small.getdata())
    light = sum(1 for r, g, b in px if r > 225 and g > 225 and b > 225) / len(px)
    colours = len(set((r // 32, g // 32, b // 32) for r, g, b in px))
    return light >= 0.30 and colours <= 120


def _prepare(raw: bytes) -> Optional[tuple]:
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(raw))
        img.load()
    except Exception:
        return None
    w, h = img.size
    if w < MIN_W or h < MIN_H or w / h > 5 or h / w > 4:
        return None
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[-1])
        img = bg
    img = img.convert("RGB")
    if not _looks_like_diagram(img):
        return None
    scale = min(1.0, MAX_SIDE / max(w, h))
    if scale < 1.0:
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=82, optimize=True)
    return img.size[0], img.size[1], out.getvalue()


def _from_pdf(path: Path) -> List[tuple]:
    import pymupdf
    found = []
    doc = pymupdf.open(str(path))
    for pno in range(doc.page_count):
        page = doc[pno]
        blocks = [b for b in page.get_text("blocks") if b[6] == 0 and b[4].strip()]
        title = ""
        for b in sorted(blocks, key=lambda b: (b[1], b[0]))[:6]:
            line = b[4].strip().splitlines()[0]
            if _clean_caption(line):
                title = line
                break
        for info in page.get_images(full=True):
            xref = info[0]
            try:
                rects = page.get_image_rects(xref)
                base = doc.extract_image(xref)
            except Exception:
                continue
            if not base or not base.get("image"):
                continue
            options = []
            if rects:
                r = rects[0]
                # a "Fig. 3: ..." line just below the picture, the closest heading above it, then the page title
                options += [b[4] for b in blocks if 0 <= b[1] - r.y1 < 40 and re.match(r"\s*fig", b[4], re.I)]
                above = sorted((b for b in blocks if 0 <= r.y0 - b[3] < 120), key=lambda b: -b[3])
                options += [b[4].strip().splitlines()[-1] for b in above[:2]]
            options.append(title)
            cap = next((c for c in (_clean_caption(o) for o in options) if c), "")
            found.append((pno, cap, base["image"]))
    return found


def _from_pptx(path: Path) -> List[tuple]:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    found = []
    prs = Presentation(str(path))

    def pictures(shapes):
        for sh in shapes:
            if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
                yield from pictures(sh.shapes)
            elif sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                yield sh

    for sno, slide in enumerate(prs.slides):
        title = ""
        try:
            if slide.shapes.title is not None and slide.shapes.title.has_text_frame:
                title = slide.shapes.title.text_frame.text
        except Exception:
            title = ""
        if not title:
            for sh in slide.shapes:
                if getattr(sh, "has_text_frame", False) and sh.text_frame.text.strip():
                    title = sh.text_frame.text.strip().splitlines()[0]
                    break
        for pic in pictures(slide.shapes):
            try:
                found.append((sno, _clean_caption(title), pic.image.blob))
            except Exception:
                continue
    return found


def _from_docx(path: Path) -> List[tuple]:
    import docx
    from docx.oxml.ns import qn
    found = []
    d = docx.Document(str(path))
    last_text = ""
    for i, p in enumerate(d.paragraphs):
        blips = p._p.findall(".//" + qn("a:blip"))
        for blip in blips:
            rid = blip.get(qn("r:embed"))
            part = d.part.related_parts.get(rid) if rid else None
            if part is not None and getattr(part, "blob", None):
                found.append((i, _clean_caption(last_text), part.blob))
        if p.text.strip():
            last_text = p.text.strip()
    return found


def images_for_file(path: Path) -> List[MaterialImage]:
    """The diagram-like figures of one uploaded file, extracted once (cached on disk)."""
    try:
        st = path.stat()
    except OSError:
        return []
    key = hashlib.sha1(f"{path.name}:{st.st_size}:{st.st_mtime}:v3".encode()).hexdigest()
    if key in _MEM:
        return _MEM[key]
    cache = _CACHE_DIR / f"{key}.json"
    if cache.exists():
        try:
            items = [MaterialImage(**x) for x in json.loads(cache.read_text(encoding="utf-8"))]
            _MEM[key] = items
            return items
        except Exception:
            pass
    ext = path.suffix.lower()
    try:
        raw = _from_pdf(path) if ext == ".pdf" else _from_pptx(path) if ext == ".pptx" else _from_docx(path) if ext == ".docx" else []
    except Exception as e:           # an unreadable file must never block generation
        logger.warning("could not read figures from %s: %s", path.name, e)
        raw = []
    # the same picture on several pages/slides is a logo or template art
    counts: Dict[str, int] = {}
    for _, _, blob in raw:
        h = hashlib.md5(blob).hexdigest()
        counts[h] = counts.get(h, 0) + 1
    items: List[MaterialImage] = []
    seen = set()
    per_caption: Dict[str, int] = {}
    for _, cap, blob in raw:
        h = hashlib.md5(blob).hexdigest()
        if counts[h] >= 3 or h in seen or not cap or per_caption.get(cap.lower(), 0) >= 2:
            continue
        seen.add(h)
        prep = _prepare(blob)
        if not prep:
            continue
        w, hh, jpeg = prep
        per_caption[cap.lower()] = per_caption.get(cap.lower(), 0) + 1
        items.append(MaterialImage(caption=cap, width=w, height=hh, b64=base64.b64encode(jpeg).decode("ascii"),
                                   key=hashlib.sha1(jpeg).hexdigest()[:12]))
        if len(items) >= MAX_PER_FILE:
            break
    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps([x.__dict__ for x in items]), encoding="utf-8")
    except Exception:
        pass
    _MEM[key] = items
    return items


def images_for_module(module) -> List[MaterialImage]:
    """Figures from every material uploaded for this module."""
    from app.services import material_store
    out: List[MaterialImage] = []
    names = material_store.material_names(getattr(module, "additional_materials", None))
    text = getattr(module, "extracted_text", "") or ""
    _, blocks = material_store.split(text)
    names += [n for n, _ in blocks if n not in names]
    for n in names:
        p = material_store._find_upload(n)
        if p is not None:
            out += images_for_file(p)
    return out
