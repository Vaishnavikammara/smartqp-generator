"""
Keeps the TEXT of uploaded course materials with their module.

A module's text is "<course-plan description>" followed by one block per uploaded material:
    --- Uploaded Document: <file name> ---
    <text of the file>
Older saves kept only the file names; their text is re-read from the uploaded files (cached on disk).
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Iterable, List, Tuple

from app.config import UPLOAD_DIR

logger = logging.getLogger(__name__)

MARKER = re.compile(r"\n*-{3}\s*(?:Uploaded |Supporting )?Document:\s*(?P<name>[^\n]*?)\s*-{3}\n?", re.I)
_CACHE_DIR = Path(UPLOAD_DIR) / ".material_text"


def split(text: str) -> Tuple[str, List[Tuple[str, str]]]:
    """(course-plan part, [(file name, material text), ...])."""
    text = text or ""
    marks = list(MARKER.finditer(text))
    if not marks:
        return text, []
    base = text[:marks[0].start()].rstrip()
    blocks = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end():end].strip()
        if body:
            blocks.append((m.group("name").strip(), body))
    return base, blocks


def join(base: str, blocks: Iterable[Tuple[str, str]]) -> str:
    out = (base or "").rstrip()
    for name, body in blocks:
        out += f"\n\n--- Uploaded Document: {name} ---\n{body.strip()}"
    return out


def _find_upload(name: str) -> Path | None:
    """The newest uploaded copy of a file (uploads are saved as '<prefix>_<uuid>_<name>')."""
    if not name:
        return None
    try:
        hits = [p for p in Path(UPLOAD_DIR).glob("*") if p.is_file() and p.name.endswith("_" + name)]
    except Exception:
        return None
    return max(hits, key=lambda p: p.stat().st_mtime) if hits else None


def read_upload(name: str) -> str:
    """Text of an uploaded material, extracted once and cached next to the uploads."""
    path = _find_upload(name)
    if path is None:
        return ""
    key = hashlib.sha1(f"{path.name}:{path.stat().st_size}:{path.stat().st_mtime}".encode()).hexdigest()
    cache = _CACHE_DIR / f"{key}.txt"
    if cache.exists():
        return cache.read_text(encoding="utf-8", errors="ignore")
    try:
        from app.services.doc_parser import extract_text_from_file
        text, _ = extract_text_from_file(str(path), name)
    except Exception as e:      # an unreadable file must never block saving or generation
        logger.warning("could not read uploaded material %s: %s", name, e)
        return ""
    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache.write_text(text or "", encoding="utf-8")
    except Exception:
        pass
    return text or ""


def material_names(raw) -> List[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(x) for x in raw if x]
    try:
        v = json.loads(raw)
        return [str(x) for x in v if x] if isinstance(v, list) else [str(v)]
    except Exception:
        return [str(raw)]


def with_materials(base_text: str, incoming_text: str, names) -> str:
    """Module text = course-plan description + every uploaded material's text. Material already present in
    `incoming_text` is kept; a material known only by name is re-read from its uploaded file."""
    _, blocks = split(incoming_text or "")
    have = {n.lower() for n, _ in blocks}
    for n in material_names(names):
        if n.lower() not in have:
            body = read_upload(n)
            if body.strip():
                blocks.append((n, body))
                have.add(n.lower())
    base, _ = split(base_text or "")
    return join(base, blocks)
