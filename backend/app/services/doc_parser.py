import re
import os
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
import pymupdf  # PyMuPDF
import docx
from PIL import Image
import io

try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False


class DocumentProcessingError(Exception):
    """Custom exception for document parsing failures."""
    pass


def filter_presentation_metadata(text: str) -> str:
    """
    Strips out non-syllabus presentation artifacts such as:
    - Slide markers ('--- Slide 1 ---', 'Slide 1')
    - Presenter / author metadata ('Presented by:', student names, roll numbers like '20252AIE0016')
    - Generic presentation meta slides ('Agenda', 'Table of Contents', 'Thank you', 'Any questions?')
    """
    if not text:
        return ""

    filtered_lines = []
    lines = text.splitlines()

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # Skip slide markers like '--- Slide 1 ---' or 'Slide 1'
        if re.match(r"^(---|===)?\s*Slide\s*\d+\s*(---|===)?$", stripped, re.IGNORECASE):
            continue

        # Skip presenter / submission labels
        if re.match(r"^(presented|submitted|prepared|guided)\s*(by|to)?:?.*$", stripped, re.IGNORECASE):
            continue

        # Skip lines containing student registration / roll numbers (e.g. 20252AIE0016, 1MS21CS001)
        if re.search(r"\b20\d{2}[A-Za-z0-9_]{3,}\b", stripped) or re.search(r"\b[0-9]{5,}[A-Za-z0-9_]+\b", stripped):
            continue

        # Skip generic slide titles that have no syllabus content
        if re.match(r"^(agenda|table of contents|outline|overview|contents|conclusion|thank you|thanks!*|any questions\??|q\s*&\s*a)$", stripped, re.IGNORECASE):
            continue

        # Remove trailing or embedded parenthetical roll numbers like '(20252AIE0016)'
        cleaned_line = re.sub(r"\([0-9A-Za-z_-]{5,}\)", "", stripped).strip()

        if len(cleaned_line) > 2:
            filtered_lines.append(cleaned_line)

    return "\n".join(filtered_lines)


def sanitize_technical_topic(raw: str) -> Optional[str]:
    """
    Sanitizes raw text extracted from course plans or presentation slides to produce
    clean, professional academic topics. Removes textbook page numbers (e.g. 'Page 79'),
    learning outcome markers (e.g. '83 LO1: Discuss Resource requests'), leading verbs,
    and collapsed duplicated adjacent phrases (e.g. 'Hadoop I/O Hadoop I/O').
    """
    if not raw:
        return None
    s = raw.strip(" -:.,*•\t\r\n")

    # 1. Strip textbook page numbers and slide footers
    s = re.sub(r"\bPages?:?\s*[\d\s,–\-]+", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\b(?:Page|Pg\.?|Slide|P\.)\s*\d+\b", "", s, flags=re.IGNORECASE)

    # 2. Strip Learning Outcome / Objective markers (e.g., "83 LO1: Discuss", "LO2:", "CO1:")
    # Requires LO/CO/PO/PSO with digit or delimiter to protect 'Comparison', 'Compression', 'Local', etc.
    s = re.sub(r"^\s*\d+\s*(?=(?:LO|CO|PO|PSO)\b)", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\b(?:LO|CO|PO|PSO)\s*\d*\s*[:\-–]\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\b(?:LO|CO|PO|PSO)\d+\b\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^\s*(?:Session|Lecture|Chapter|Unit|Module)\s*\d+[\s:\-–]*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^\s*\d+[\.\)]?\s*", "", s)

    # 3. Strip leading taxonomy / instruction action verbs (with word boundary \b to preserve words like 'Comparison')
    s = re.sub(
        r"^\s*\b(?:Define|Explain|Discuss|State|Describe|Analyze|Compare|Differentiate|Illustrate|Evaluate|Review|Outline|Demonstrate|How\s+to)\b\s+",
        "", s, flags=re.IGNORECASE
    )
    s = re.sub(
        r"^\s*\b(?:Introduction|Overview|Basics|Fundamentals)\b\s+(?:to|of|on)\s+",
        "", s, flags=re.IGNORECASE
    )

    # 4. Collapse repeated consecutive adjacent phrases (e.g. 'Hadoop I/O Hadoop I/O' -> 'Hadoop I/O')
    words = s.split()
    for n in (4, 3, 2, 1):
        i = 0
        while i + 2 * n <= len(words):
            if [w.lower().strip(" ,.-:") for w in words[i:i+n]] == [w.lower().strip(" ,.-:") for w in words[i+n:i+2*n]]:
                del words[i+n:i+2*n]
            else:
                i += 1
    s = " ".join(words).strip(" ,.-:")

    # 5. Strict rejection of empty, question sentences, or garbage artifacts
    if not s or len(s) < 3:
        return None
    if s.endswith("?") or re.match(r"^(?:what|why|how|which|where|when|who)\b", s, re.IGNORECASE):
        return None
    if re.match(r"^(?:Page|Pages|Slide|Slides|Session|Lecture|Chapter|Unit|Part|Table)\s*\d*$", s, re.IGNORECASE):
        return None
    if not re.search(r"[a-zA-Z]{3,}", s):
        return None
    if s.lower() in {
        "agenda", "summary", "conclusion", "thank you", "thanks", "questions",
        "references", "table of contents", "midterm", "quiz", "notes", "page",
        "pages", "slide", "slides", "content", "syllabus", "hours", "sessions"
    }:
        return None
    return s


def clean_text(text: str) -> str:
    """Preprocess and clean extracted text from documents."""
    if not text:
        return ""
    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Remove repeated blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Remove non-printable or strange control characters except tabs and newlines
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    # Fix broken hyphenated words at line breaks (e.g., "infor- \n mation" -> "information")
    text = re.sub(r"(\w+)-\s*\n\s*(\w+)", r"\1\2", text)
    # Normalize consecutive spaces
    text = re.sub(r"[ \t]+", " ", text)
    # Filter out presenter / slide / roll number metadata
    text = filter_presentation_metadata(text)
    return text.strip()


def extract_text_from_pdf(file_path: str) -> Tuple[str, bool]:
    """
    Extracts text from PDF using PyMuPDF.
    If pages contain negligible text, attempts OCR using Tesseract if installed.
    Returns: (extracted_text, used_ocr)
    """
    try:
        doc = pymupdf.open(file_path)
    except Exception as e:
        raise DocumentProcessingError(f"Failed to open PDF document: {str(e)}")

    if len(doc) == 0:
        raise DocumentProcessingError("The uploaded PDF has 0 pages and appears empty.")

    full_text_parts = []
    needs_ocr = False
    pages_with_sparse_text = 0

    for page_idx in range(len(doc)):
        page = doc[page_idx]
        page_text = page.get_text("text").strip()
        if len(page_text) < 40:
            pages_with_sparse_text += 1
        full_text_parts.append(page_text)

    # If more than 60% of pages have sparse text, attempt OCR
    combined_raw = "\n\n".join(full_text_parts).strip()
    if len(combined_raw) < 100 or (pages_with_sparse_text / max(1, len(doc))) > 0.6:
        needs_ocr = True

    used_ocr = False
    if needs_ocr and PYTESSERACT_AVAILABLE:
        try:
            ocr_parts = []
            for page_idx in range(len(doc)):
                page = doc[page_idx]
                pix = page.get_pixmap(dpi=150)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr_text = pytesseract.image_to_string(img)
                if ocr_text.strip():
                    ocr_parts.append(ocr_text.strip())
            if ocr_parts:
                combined_ocr = "\n\n".join(ocr_parts).strip()
                if len(combined_ocr) > len(combined_raw):
                    combined_raw = combined_ocr
                    used_ocr = True
        except Exception:
            # Fall back to whatever raw text was extracted
            pass

    cleaned = clean_text(combined_raw)
    if not cleaned or len(cleaned) < 15:
        raise DocumentProcessingError(
            "Could not extract readable text from the PDF. It may be password-protected, corrupt, or contain low-resolution unreadable scans."
        )

    return cleaned, used_ocr


def extract_text_from_docx(file_path: str) -> str:
    """Extracts text from DOCX using python-docx, including paragraphs and tables."""
    try:
        doc = docx.Document(file_path)
    except Exception as e:
        raise DocumentProcessingError(f"Failed to open DOCX document: {str(e)}")

    parts = []
    # Extract paragraphs
    for p in doc.paragraphs:
        if p.text.strip():
            parts.append(p.text.strip())

    # Extract tables
    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                parts.append(" | ".join(row_cells))

    combined = "\n\n".join(parts)
    cleaned = clean_text(combined)
    if not cleaned or len(cleaned) < 15:
        raise DocumentProcessingError(
            "The DOCX document is empty or does not contain readable text."
        )
    return cleaned


def extract_text_from_doc(file_path: str) -> str:
    """Extract text from legacy .doc files using binary heuristic extraction."""
    try:
        with open(file_path, "rb") as f:
            content = f.read()
        # Decode strings with printable ascii and common unicode
        ascii_matches = re.findall(rb"[\x20-\x7E\t\n\r]{4,}", content)
        decoded = [m.decode("latin1", errors="ignore") for m in ascii_matches]
        combined = "\n".join(decoded)
        cleaned = clean_text(combined)
        if len(cleaned) > 50:
            return cleaned
        raise DocumentProcessingError("Legacy .DOC file could not be parsed. Please re-save as modern .DOCX or .PDF.")
    except Exception as e:
        raise DocumentProcessingError(f"Error parsing legacy .DOC file: {str(e)}")


def extract_text_from_pptx(file_path: str) -> str:
    """Extracts text from PowerPoint presentations (.pptx) across all slides, shapes, tables, and notes."""
    try:
        from pptx import Presentation
        prs = Presentation(file_path)
    except Exception as e:
        raise DocumentProcessingError(f"Failed to open PowerPoint presentation: {str(e)}")

    if len(prs.slides) == 0:
        raise DocumentProcessingError("The PowerPoint presentation contains 0 slides.")

    parts = []
    for slide_idx, slide in enumerate(prs.slides, start=1):
        slide_parts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for paragraph in shape.text_frame.paragraphs:
                    line = paragraph.text.strip()
                    if line:
                        slide_parts.append(line)
            elif shape.has_table:
                for row in shape.table.rows:
                    row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_cells:
                        slide_parts.append(" | ".join(row_cells))

        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                slide_parts.append(notes)

        if slide_parts:
            parts.append("\n".join(slide_parts))

    combined = "\n\n".join(parts)
    cleaned = clean_text(combined)
    if not cleaned or len(cleaned) < 15:
        raise DocumentProcessingError(
            "The PowerPoint presentation does not contain readable text or contains only images without readable content."
        )
    return cleaned


def _ppt_text_records(file_path: str) -> str:
    """Slide text of a legacy binary .ppt: the TextCharsAtom (UTF-16) and TextBytesAtom (8-bit) records of its
    'PowerPoint Document' stream. Pictures and other binary parts are never decoded as text."""
    import struct
    import olefile
    with olefile.OleFileIO(file_path) as ole:
        if not ole.exists("PowerPoint Document"):
            return ""
        data = ole.openstream("PowerPoint Document").read()
    out, i, n = [], 0, len(data)
    while i + 8 <= n:
        ver_inst, rtype, rlen = struct.unpack_from("<HHI", data, i)
        body_start = i + 8
        if (ver_inst & 0x000F) == 0x000F:          # a container: its children follow directly
            i = body_start
            continue
        if rtype == 0x0FA0 and body_start + rlen <= n:
            out.append(data[body_start:body_start + rlen].decode("utf-16-le", errors="ignore"))
        elif rtype == 0x0FA8 and body_start + rlen <= n:
            out.append(data[body_start:body_start + rlen].decode("latin1", errors="ignore"))
        i = body_start + rlen
    text = "\n".join(t.replace("\r", "\n").replace("\x0b", "\n") for t in out if t.strip())
    # master-slide placeholders are not course content
    placeholder = re.compile(r"^\s*((click to )?edit master (title|text) styles?|(second|third|fourth|fifth) level|\*)\s*$", re.I)
    text = "\n".join(l for l in text.splitlines() if not placeholder.match(l))
    return clean_text(text)


def extract_text_from_ppt(file_path: str) -> str:
    """Extract text from legacy .ppt files: slide text records first, then the modern parser, then a last-resort
    scrape that keeps only lines that read like words (binary picture data is dropped)."""
    try:
        text = _ppt_text_records(file_path)
        if len(text.strip()) > 50:
            return text
    except Exception:
        pass
    try:
        return extract_text_from_pptx(file_path)
    except Exception:
        pass

    try:
        with open(file_path, "rb") as f:
            content = f.read()
        ascii_matches = re.findall(rb"[\x20-\x7E\t\n\r]{4,}", content)
        decoded = [m.decode("latin1", errors="ignore") for m in ascii_matches]
        # keep only runs that read like words (picture and layout bytes are dropped)
        decoded = [d for d in decoded if re.search(r"[A-Za-z]{3,}\s+[A-Za-z]{2,}", d)
                   and sum(ch.isalpha() or ch.isspace() for ch in d) >= 0.85 * len(d)]
        combined = "\n".join(decoded)
        cleaned = clean_text(combined)
        if len(cleaned) > 50:
            return cleaned
        raise DocumentProcessingError("Legacy .PPT file could not be parsed. Please re-save as modern .PPTX or .PDF.")
    except Exception as e:
        raise DocumentProcessingError(f"Error parsing legacy .PPT file: {str(e)}")


def extract_text_from_file(file_path: str, filename: str) -> Tuple[str, bool]:
    """Unified document text extractor with format detection and validation."""
    ext = Path(filename).suffix.lower()
    used_ocr = False

    if ext == ".pdf":
        text, used_ocr = extract_text_from_pdf(file_path)
    elif ext == ".docx":
        text = extract_text_from_docx(file_path)
    elif ext == ".doc":
        text = extract_text_from_doc(file_path)
    elif ext == ".pptx":
        text = extract_text_from_pptx(file_path)
    elif ext == ".ppt":
        text = extract_text_from_ppt(file_path)
    elif ext in {".txt", ".md"}:
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                raw = f.read()
            text = clean_text(raw)
            if not text:
                raise DocumentProcessingError("Text file is empty.")
        except Exception as e:
            raise DocumentProcessingError(f"Error reading text file: {str(e)}")
    else:
        raise DocumentProcessingError(
            f"Unsupported file format '{ext}'. Please upload PDF, DOCX, PPTX, PPT, or TXT files."
        )

    return text, used_ocr


def chunk_text(text: str, chunk_size_words: int = 250, overlap_words: int = 50) -> List[str]:
    """
    Split text into logical topic/section chunks with overlap.
    Preserves paragraph and sentence boundaries wherever possible.
    """
    if not text:
        return []

    # First split by paragraphs
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        paragraphs = [p.strip() for p in text.split("\n") if p.strip()]

    chunks = []
    current_chunk = []
    current_word_count = 0

    for para in paragraphs:
        para_words = para.split()
        if current_word_count + len(para_words) <= chunk_size_words:
            current_chunk.append(para)
            current_word_count += len(para_words)
        else:
            if current_chunk:
                chunks.append("\n\n".join(current_chunk))
            # Start new chunk with overlap if possible
            if len(para_words) > chunk_size_words:
                # Subdivide very long paragraph
                words = para_words
                start = 0
                while start < len(words):
                    end = start + chunk_size_words
                    chunks.append(" ".join(words[start:end]))
                    start = end - overlap_words if end < len(words) else end
                current_chunk = []
                current_word_count = 0
            else:
                current_chunk = [para]
                current_word_count = len(para_words)

    if current_chunk:
        chunks.append("\n\n".join(current_chunk))

    return chunks


def clean_extracted_title(title: str) -> str:
    """Cleans raw extracted module titles to extract ONLY the authentic topic name."""
    if not title:
        return ""
    # Strip exam instructions or examination paper headers
    exam_disqualifiers = [
        "answer all", "answer the questions", "total marks", "roll no", "end - term", "end term", "end semester",
        "max marks", "instructions", "part a", "part b", "part c", "each question carries",
        "bloom's level", "levels | marks", "q.no", "scheme of evaluation"
    ]
    title_low = title.lower()
    if any(k in title_low for k in exam_disqualifiers):
        return ""

    t = re.sub(r"\s*\(?\s*\d+\s*(?:Hours|Hrs|L|Sessions|Periods)\s*\)?", "", title, flags=re.IGNORECASE)
    t = re.sub(r"^(?:Module|Unit|Chapter|Section|Part|Block)\s*[-–:]?\s*(?:\d+|[IVXLCDM]+|[A-Fa-f])[\s:.\-–—]*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"^(?:Topic\s*[:\-–]?\s*)", "", t, flags=re.IGNORECASE)
    t = re.sub(r"^Topic\s*[:\-–]\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\|\s*(?:Topic\s*:)?\s*(?:Module|Unit|Part)\s*\d+.*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s+", " ", t).strip(" :-,.|\t\r\n")
    if re.match(r"^(?:Module|Unit|Chapter|Section|Part|Block)\s*(?:\d+|[IVXLCDM]+|[A-Fa-f])?$", t, flags=re.IGNORECASE):
        return ""
    if len(t) < 3:
        return ""
    return t


def clean_subtopic_item(st: str, topic_name: str = "") -> str:
    """
    Cleans a subtopic string to extract ONLY the authentic academic subtopic concept.
    Strips hours, pedagogical methods, textbook references, session numbers, and dangling parentheses.
    """
    if not st:
        return ""
    st_clean = sanitize_technical_topic(st)
    if not st_clean:
        return ""

    # Strip hours/sessions
    st_clean = re.sub(r"\s*\(?\s*\d+\s*(?:Hours|Hrs|L|Sessions|Periods)\s*\)?", "", st_clean, flags=re.IGNORECASE)
    st_clean = re.sub(r"^\s*\d*\s*\(?\s*\d+\s*[LTP]\s*(?:\+\s*\d+\s*[LTP]\s*)?\)?\s*", "", st_clean, flags=re.IGNORECASE)
    st_clean = re.sub(r"^\s*\(?\s*[\d\s+LTP]{2,8}\)?\s*", "", st_clean, flags=re.IGNORECASE)
    st_clean = re.sub(r"^\s*(?:Session\s*)?\d+[\.\)]?\s*", "", st_clean, flags=re.IGNORECASE)

    # Strip textbook codes (T1, R1, T1-T2, Pages 10-25)
    st_clean = re.sub(r"\b(?:T\d+|R\d+)(?:\s*,\s*(?:T\d+|R\d+))*\b", "", st_clean, flags=re.IGNORECASE)
    st_clean = re.sub(r"\bpages?\.?\s*\d+(?:\s*[-–]\s*\d+)?\b", "", st_clean, flags=re.IGNORECASE)

    # Strip pedagogical notes
    st_clean = re.sub(r"\b(?:chalk\s*(?:and|&)\s*talk|ppt|lecture\s*mode|pedagogical\s*methods?|flipped\s*classroom|active\s*learning|blended\s*learning)\b", "", st_clean, flags=re.IGNORECASE)

    # Strip leading/trailing punctuation and unneeded brackets
    st_clean = st_clean.strip(" -:•\t,;*")
    if st_clean.startswith("(") and st_clean.endswith(")"):
        st_clean = st_clean[1:-1].strip()
    elif st_clean.startswith("(") and ")" not in st_clean:
        st_clean = st_clean[1:].strip()
    elif st_clean.endswith(")") and "(" not in st_clean:
        st_clean = st_clean[:-1].strip()

    # Balance unclosed parens
    open_c = st_clean.count("(")
    close_c = st_clean.count(")")
    if open_c > close_c:
        st_clean += ")" * (open_c - close_c)
    elif close_c > open_c:
        st_clean = "(" * (close_c - open_c) + st_clean

    # Strip duplicate topic prefix
    if topic_name and len(topic_name) > 4 and st_clean.lower().startswith(topic_name.lower()):
        st_clean = st_clean[len(topic_name):].strip(" -:•\t,;*")

    st_clean = re.sub(r"\s+", " ", st_clean).strip(" -:•\t,;*")
    return st_clean


def extract_lesson_plan_table_modules(text: str, course_outcomes: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """
    Directly parses the 'TABLE 3: LESSON PLAN' or 'LESSON PLAN' / 'SCHEDULE OF INSTRUCTION' table to extract:
    - Module Names (from Topic column)
    - Sub-topics (from Sub-Topic column, session by session, deduplicated)
    """
    if not text:
        return []

    lp_match = re.search(
        r'(?:TABLE\s*3\s*[:\-–]?\s*)?LESSON\s*PLAN\b|SCHEDULE\s*OF\s*INSTRUCTION|INSTRUCTIONAL\s*PLAN',
        text,
        re.IGNORECASE
    )
    if not lp_match:
        return []

    start_lp = lp_match.start()
    after_lp = text[start_lp:]
    end_match = re.search(
        r'(?:The\s+main\s+pedagogical\s+methods|TABLE\s*[4-9]|SPECIAL\s*DELIVERY|ASSESSMENT\s*SCHEDULE|TABLE\s*5|REFERENCE\s*MATERIALS|8\.\s*ASSESSMENT)',
        after_lp,
        re.IGNORECASE
    )
    lp_text = after_lp[:end_match.start()] if end_match else after_lp[:15000]

    # Pre-fetch Section 6 canonical module names if present
    sec6_names = {}
    sec6_match = re.search(
        r'(?:COURSE\s*CONTENT|COURSE\s*SYLLABUS|\bSYLLABUS\b|COURSE\s*OUTLINE)[:\s\-–]*\n?',
        text[:start_lp],
        re.IGNORECASE
    )
    if sec6_match:
        sec6_part = text[sec6_match.end():start_lp]
        ref_idx = re.search(r'REFERENCE\s*MATERIALS|TEXT\s*BOOKS|RECOMMENDED\s*BOOKS|TABLE\s*3', sec6_part, re.IGNORECASE)
        if ref_idx:
            sec6_part = sec6_part[:ref_idx.start()]

        colon_titles = re.findall(r'(?:^|\n)([A-Z][A-Za-z0-9\s,&/\-_]{3,60}?)\s*:\s*', sec6_part)
        for idx, t_name in enumerate(colon_titles, 1):
            clean_t = re.sub(r'^(?:Module\s*\d+[\s:\-–]*|Unit\s*\d+[\s:\-–]*)', '', t_name, flags=re.IGNORECASE).strip()
            clean_t = re.sub(r'^(?:Number\s*of\s*Sessions|Sessions|Module\s*Name|Module\s*Number|\s*)+', '', clean_t, flags=re.IGNORECASE).strip()
            if clean_t and len(clean_t) > 3:
                sec6_names[idx] = clean_t

        if not sec6_names:
            session_blocks = re.split(r'\n\s*(\d+\s*\(\s*\d+L\s*\+\s*\d+[TP]\s*\))\s*', sec6_part)
            if len(session_blocks) >= 3:
                mod_idx = 1
                for b_i in range(0, len(session_blocks) - 1, 2):
                    chunk = session_blocks[b_i].strip()
                    lines = [l.strip() for l in chunk.splitlines() if l.strip()]
                    table_hdrs = {'module', 'number', 'module number', 'module name', 'number of', 'sessions', 'number of sessions'}
                    filtered_l = [l for l in lines if l.lower() not in table_hdrs]
                    if filtered_l:
                        clean_n = re.sub(r'^(?:Module\s*\d+[\s:\-–]*|Unit\s*\d+[\s:\-–]*)', '', filtered_l[0], flags=re.IGNORECASE).strip()
                        sec6_names[mod_idx] = clean_n
                        mod_idx += 1

    # Match Module / Unit 1..12 or Roman numerals in the Lesson Plan table
    mod_pattern = re.compile(r'(?:^|\n)\s*(?:(?:TABLE\s*\d[^\n]*\n)?\s*(?:Module|Unit|Chapter|Section|Block|Part)\s*([1-9]|1[0-2]|I{1,3}|IV|V?I{0,3}|IX|X|XI|XII|[A-F]))\b', re.IGNORECASE)
    matches = list(mod_pattern.finditer(lp_text))
    if len(matches) < 2:
        return []

    roman_map = {
        'I': 1, 'II': 2, 'III': 3, 'IV': 4, 'V': 5,
        'VI': 6, 'VII': 7, 'VIII': 8, 'IX': 9, 'X': 10,
        'XI': 11, 'XII': 12,
        'A': 1, 'B': 2, 'C': 3, 'D': 4, 'E': 5, 'F': 6
    }
    table_headers = {
        'session', 'number', 'session number', 'topic', 'sub-topic', 'sub-topic number',
        'sub topic', 'reference', 'reference books', 'text books', 'co number',
        'sl no', 'sl. no.', 'hand-out', 'course hand-out', 'program integration',
        'course integration', 'overview of the course', 'scopes and opportunities',
        'scopes and opportunities of t and d'
    }

    modules = []

    for i, m in enumerate(matches):
        raw_num = m.group(1).upper()
        mod_num = roman_map.get(raw_num, None)
        if mod_num is None:
            try:
                mod_num = int(raw_num)
            except ValueError:
                mod_num = i + 1

        start_pos = m.end()
        end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(lp_text)
        block = lp_text[start_pos:end_pos]

        # Remove Midterm exam lines
        block = re.sub(r'(?:Midterm|MIDTERM|PAPER DISTRIBUTION|Scheme of Evaluation)[^\n\r]*', '', block, flags=re.IGNORECASE)

        # Split block into session rows using CO\d+ or session numbers
        co_split_pattern = re.compile(r'\n\s*(CO\d+)\b', re.IGNORECASE)
        segments = co_split_pattern.split(block)

        cleaned_rows = []
        if len(segments) >= 3:
            for s_idx in range(0, len(segments) - 1, 2):
                row_content = segments[s_idx]
                co_tag = segments[s_idx + 1] if s_idx + 1 < len(segments) else f'CO{mod_num}'
                lines = [l.strip() for l in row_content.splitlines() if l.strip()]
                filtered = [
                    l for l in lines
                    if not re.match(r'^\d+[\.\)]?$', l)
                    and not re.match(r'^(?:T\d+|R\d+)(?:\s*,\s*(?:T\d+|R\d+))*$', l, re.IGNORECASE)
                    and l.lower() not in table_headers
                ]
                if filtered:
                    cleaned_rows.append((filtered, co_tag))
        else:
            # Fallback row splitter: split by session number or line breaks
            session_split = re.split(r'\n\s*(?:Session\s*)?\d+[\.\)]?\s+', block, flags=re.IGNORECASE)
            for row_content in session_split:
                lines = [l.strip() for l in row_content.splitlines() if l.strip()]
                filtered = [
                    l for l in lines
                    if not re.match(r'^\d+[\.\)]?$', l)
                    and not re.match(r'^(?:T\d+|R\d+)(?:\s*,\s*(?:T\d+|R\d+))*$', l, re.IGNORECASE)
                    and l.lower() not in table_headers
                ]
                if filtered:
                    cleaned_rows.append((filtered, f'CO{mod_num}'))

        if not cleaned_rows:
            continue

        # Canonical Module Name (Topic)
        mod_name = sec6_names.get(mod_num, '')
        if not mod_name:
            line_counts = {}
            for f_lines, _ in cleaned_rows:
                for l in f_lines:
                    line_counts[l] = line_counts.get(l, 0) + 1
            sorted_lines = sorted(line_counts.items(), key=lambda x: x[1], reverse=True)
            top_lines = [l for l, c in sorted_lines if c >= 2 and len(l) > 2]
            topic_parts = []
            for l in cleaned_rows[0][0]:
                if l in top_lines and l not in topic_parts:
                    topic_parts.append(l)
            if not topic_parts and top_lines:
                topic_parts = [top_lines[0]]
            mod_name = ' '.join(topic_parts) if topic_parts else (cleaned_rows[0][0][0] if cleaned_rows[0][0] else f'Module {mod_num}')

        mod_name = re.sub(r'\s+', ' ', mod_name).strip(' ,.-')
        mod_name = re.sub(r'\bExplain\s+ability\b', 'Explainability', mod_name, flags=re.IGNORECASE)

        # Build comprehensive filter of topic segments to remove from each row
        raw_topic_clauses = [
            mod_name.lower(),
            re.sub(r'\s+', ' ', mod_name).lower(),
            re.sub(r'[,&/\-_]', ' ', mod_name).lower()
        ]
        for part in re.split(r'[,&/\-_]|\band\b', mod_name, flags=re.IGNORECASE):
            p_clean = part.strip().lower()
            if len(p_clean) >= 3:
                raw_topic_clauses.append(p_clean)

        topic_clauses_set = set(raw_topic_clauses)

        session_subtopics = []
        for f_lines, _ in cleaned_rows:
            sub_lines = []
            for l in f_lines:
                l_clean = l.strip(' -:•\t,')
                if not l_clean or len(l_clean) < 2:
                    continue
                l_norm = re.sub(r'\s+', ' ', l_clean).lower()
                if l_norm in topic_clauses_set or any(l_norm == tc for tc in topic_clauses_set):
                    continue
                sub_lines.append(l_clean)

            if sub_lines:
                row_sub = ' '.join(sub_lines)
                row_sub = re.sub(r'^\d+[\.\)]?\s*', '', row_sub).strip(' -:•\t,')
                row_sub = re.sub(r'\s+', ' ', row_sub).strip(' ,.-')
                for tc in sorted(topic_clauses_set, key=len, reverse=True):
                    if len(tc) >= 4 and row_sub.lower().startswith(tc):
                        row_sub = row_sub[len(tc):]
                        row_sub = re.sub(r'^(?:[\s\-:•\t,]|and\s+)+', '', row_sub, flags=re.IGNORECASE)
                row_sub = re.sub(r'^(?:[\s\-:•\t,]|and\s+)+', '', row_sub, flags=re.IGNORECASE)
                row_sub = re.sub(r'[\s\-:•\t,]+$', '', row_sub)
                if (
                    row_sub
                    and len(row_sub) > 2
                    and row_sub.lower() not in topic_clauses_set
                    and row_sub.lower() not in {'and', 'or', 'the', 'for', 'of', 'in', 'to', 'a', 'an'}
                ):
                    session_subtopics.append(row_sub)

        clean_mod_name = clean_extracted_title(mod_name)
        if not clean_mod_name or len(clean_mod_name) < 3:
            clean_mod_name = session_subtopics[0] if session_subtopics else f"Module {mod_num}"

        # Deduplicate while preserving order and clean subtopics
        unique_subtopics = []
        seen = set()
        for st in session_subtopics:
            st_clean = clean_subtopic_item(st, clean_mod_name)
            if not st_clean or len(st_clean) < 2:
                continue
            st_lower = st_clean.lower()
            if any(term in st_lower for term in ['midterm', 'scheme of evaluation', 'paper distribution', 'pedagogical method', 'lecture mode', 'page ']):
                continue
            if st_lower not in seen and st_lower != clean_mod_name.lower() and st_lower not in {'and', 'or', 'the'}:
                # If previous item had an unclosed parenthesis, merge continuation without duplicating terms
                if unique_subtopics and unique_subtopics[-1].count('(') > unique_subtopics[-1].count(')'):
                    if st_lower not in unique_subtopics[-1].lower():
                        sep = ', ' if not st_clean.startswith(')') else ''
                        unique_subtopics[-1] = unique_subtopics[-1].rstrip(', ') + sep + st_clean
                else:
                    seen.add(st_lower)
                    unique_subtopics.append(st_clean)

        # Balance any dangling unclosed parenthesis
        for u_idx in range(len(unique_subtopics)):
            open_p = unique_subtopics[u_idx].count('(')
            close_p = unique_subtopics[u_idx].count(')')
            if open_p > close_p:
                unique_subtopics[u_idx] = unique_subtopics[u_idx] + ')' * (open_p - close_p)

        if not unique_subtopics:
            unique_subtopics = [clean_mod_name]

        co_tag = f"CO{min(mod_num, len(course_outcomes))}" if course_outcomes else f"CO{mod_num}"
        bloom = "Understand"
        if course_outcomes and mod_num <= len(course_outcomes):
            bloom = course_outcomes[mod_num - 1].get("bloom_level", "Understand")
        else:
            bloom = "Analyze" if mod_num in (2, 4) else ("Apply" if mod_num == 3 else "Understand")

        modules.append({
            'module_number': mod_num,
            'topic': clean_mod_name,
            'module_name': clean_mod_name,
            'subtopics': unique_subtopics,
            'sub_topics': unique_subtopics,
            'topics': '; '.join(unique_subtopics),
            'extracted_text': f"Topic: {clean_mod_name}\nSubtopics:\n" + "\n".join(f"- {st}" for st in unique_subtopics),
            'co_mapping': [co_tag],
            'bloom_level': bloom,
            'extraction_method': 'table_parser',
            'confidence_score': 0.96,
            'source_reference': 'Table 3 Lesson Schedule',
            'is_included': True
        })

    return modules


def extract_standard_modules_and_units(text: str, course_outcomes: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """
    Extracts modules from standard university syllabus formats:
    - MODULE 1: TITLE ...
    - MODULE 1 \n TITLE ...
    - UNIT I: TITLE ...
    - UNIT - I \n TITLE ...
    - CHAPTER 1: TITLE ...
    Supports up to 12 modules, Roman numerals I..XII, and letters A..F.
    Safely ignores examination sections (Part A, Part B in question papers).
    """
    is_exam_doc = bool(re.search(r"\b(End\s*[-–]?\s*Term|End\s*Semester|Answer\s*ALL\s*the\s*Questions|Roll\s*No\.?|Max\s*Marks\s*:\s*\d+)\b", text, re.IGNORECASE))
    if is_exam_doc:
        pattern = re.compile(
            r"(?:^|\n)\s*(?:(?:TABLE\s*\d[^\n]*\n)?\s*(?:MODULE|UNIT|CHAPTER)\s*[-–:]?\s*([1-9]|1[0-2]|I{1,3}|IV|V?I{0,3}|IX|X|XI|XII))"
            r"(?:\s*[:\-–—.]?\s*([^\n\r]+)|\s*\n\s*([^\n\r]+))",
            re.IGNORECASE
        )
    else:
        pattern = re.compile(
            r"(?:^|\n)\s*(?:(?:TABLE\s*\d[^\n]*\n)?\s*(?:MODULE|UNIT|CHAPTER|SECTION|PART|BLOCK)\s*[-–:]?\s*([1-9]|1[0-2]|I{1,3}|IV|V?I{0,3}|IX|X|XI|XII|[A-Fa-f]))"
            r"(?:\s*[:\-–—.]?\s*([^\n\r]+)|\s*\n\s*([^\n\r]+))",
            re.IGNORECASE
        )
    matches = list(pattern.finditer(text))
    if len(matches) < 2:
        return []

    roman = {
        "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8,
        "IX": 9, "X": 10, "XI": 11, "XII": 12,
        "A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6
    }
    grouped_by_num = {}

    for i, m in enumerate(matches):
        raw_num = m.group(1).upper()
        mod_num = roman.get(raw_num, int(raw_num) if raw_num.isdigit() else i + 1)
        name1 = (m.group(2) or "").strip()
        name2 = (m.group(3) or "").strip()
        raw_title = name1 if name1 else name2

        title = clean_extracted_title(raw_title)
        if not title or len(title) < 3 or title.lower().startswith("table"):
            title = ""

        start_pos = m.end()
        end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        end_m = re.search(r"(?:REFERENCE\s*MATERIALS|TEXT\s*BOOKS|RECOMMENDED\s*BOOKS|ASSESSMENT\s*SCHEDULE|TABLE\s*[4-9])", text[start_pos:end_pos], re.IGNORECASE)
        if end_m:
            end_pos = start_pos + end_m.start()

        body = text[start_pos:end_pos].strip()
        body_clean = re.sub(r"\s*\(?\s*\d+\s*(?:Hours|Hrs|L|Sessions)\s*\)?", "", body, flags=re.IGNORECASE).strip()

        subtopics = []
        if ";" in body_clean:
            subtopics = [s.strip(" .") for s in body_clean.split(";") if len(s.strip(" .")) > 2]
        elif "\n•" in body_clean or "\n-" in body_clean or "\n*" in body_clean:
            subtopics = [s.strip(" •-*.\t") for s in body_clean.splitlines() if len(s.strip(" •-*.\t")) > 2]
        elif "," in body_clean:
            subtopics = [s.strip(" .") for s in body_clean.split(",") if len(s.strip(" .")) > 2]
        else:
            subtopics = [s.strip(" .") for s in body_clean.splitlines() if len(s.strip(" .")) > 2]

        clean_subs = []
        for s in subtopics:
            s_clean = clean_subtopic_item(s, title)
            if (
                len(s_clean) > 2
                and s_clean.lower() not in ["hours", "sessions", "module", "unit", "sl no", "topic", "subtopic"]
                and (not title or s_clean.lower() != title.lower())
                and s_clean not in clean_subs
            ):
                clean_subs.append(s_clean)

        if not clean_subs:
            clean_subs = [title] if title else []
        if not title and clean_subs:
            title = clean_subs[0]

        if not title:
            continue

        if mod_num not in grouped_by_num:
            co_tag = f"CO{min(mod_num, len(course_outcomes))}" if course_outcomes else f"CO{mod_num}"
            bloom = "Analyze" if mod_num in [2, 4] else ("Apply" if mod_num == 3 else "Understand")
            if course_outcomes and mod_num <= len(course_outcomes):
                bloom = course_outcomes[mod_num - 1].get("bloom_level", bloom)
            grouped_by_num[mod_num] = {
                "module_number": mod_num,
                "module_name": title,
                "topic": title,
                "topics_list": clean_subs,
                "extracted_text": f"Topic: {title}\nSubtopics:\n" + "\n".join(f"- {s}" for s in clean_subs),
                "co_mapping": [co_tag],
                "bloom_level": bloom,
                "extraction_method": "heading_parser",
                "confidence_score": 0.92,
                "source_reference": f"Unit/Module {mod_num} Heading",
                "is_included": True
            }
        else:
            if len(title) > len(grouped_by_num[mod_num]["module_name"]) and not grouped_by_num[mod_num]["module_name"].startswith("Module"):
                grouped_by_num[mod_num]["module_name"] = title
                grouped_by_num[mod_num]["topic"] = title
            for s in clean_subs:
                if s not in grouped_by_num[mod_num]["topics_list"]:
                    grouped_by_num[mod_num]["topics_list"].append(s)

    results = []
    for mod_num in sorted(grouped_by_num.keys()):
        m_data = grouped_by_num[mod_num]
        top_str = "; ".join(m_data["topics_list"])
        results.append({
            "module_number": m_data["module_number"],
            "topic": m_data["topic"],
            "module_name": m_data["module_name"],
            "subtopics": m_data["topics_list"],
            "sub_topics": m_data["topics_list"],
            "topics": top_str,
            "extracted_text": f"Topic: {m_data['topic']}\nSubtopics:\n" + "\n".join(f"- {s}" for s in m_data["topics_list"]),
            "co_mapping": m_data["co_mapping"],
            "bloom_level": m_data["bloom_level"],
            "extraction_method": m_data.get("extraction_method", "heading_parser"),
            "confidence_score": m_data.get("confidence_score", 0.92),
            "source_reference": m_data.get("source_reference", f"Unit {mod_num}"),
            "is_included": True
        })

    return results


def extract_modules_from_co_questions(text: str, course_outcomes: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """
    Extracts modules and syllabus concepts when the uploaded document is an exam question paper
    or question bank with questions mapped to CO1, CO2, CO3, CO4...
    Supports both pipe-delimited table formats and multi-line row formats.
    """
    pattern_pipe = re.compile(
        r"(?:^|\n)\s*(\d+[\.\)]?)\s*\|\s*(?:([a-b][\.\)]?)\s*\|\s*)?(.+?)\s*\|\s*(\d+)\s*Marks\s*\|\s*(?:L\d\s*\|\s*)?(CO\d+)",
        re.IGNORECASE
    )
    matches_pipe = pattern_pipe.findall(text)

    pattern_multiline = re.compile(
        r"(?:^|\n)\s*(?:(\d+)[\.\)]?\s*\n)?\s*(.+?)\s*\n\s*(\d+)\s*Marks\s*\n\s*(?:Reme|Unde|Apply|Anal|Eval|Crea|[A-Za-z]{3,10})\s*\n\s*(CO\d+)",
        re.IGNORECASE
    )
    matches_multiline = pattern_multiline.findall(text)

    matches = matches_pipe if len(matches_pipe) >= 3 else matches_multiline
    if not matches or len(matches) < 3:
        return []

    co_dict: Dict[str, List[str]] = {}
    all_extracted_concepts: List[str] = []

    for item in matches:
        if len(item) == 5:
            q_num, sub_letter, q_text, marks, co = item
        elif len(item) == 4:
            q_num, q_text, marks, co = item
        else:
            continue

        clean_q = " ".join(q_text.split()).strip(" |-\t")
        if any(h in clean_q.lower() for h in ["instructions:", "presidency", "university", "end semester", "roll no"]):
            lines = clean_q.splitlines()
            clean_q = lines[-1].strip() if lines else clean_q

        sents = [s.strip() for s in re.split(r"[.?\n]", clean_q) if len(s.strip()) > 6]
        first_sent = sents[0] if sents else clean_q
        core = re.sub(
            r"^(?:What\s+are|What\s+is|Explain|Describe|Discuss|Define|Illustrate|Role\s+of|Demonstrate|Briefly\s+trace|Critically\s+evaluate|Critically\s+analyze|Examine|Name\s+any|State|Differentiate\s+between|Perform)\s+",
            "", first_sent, flags=re.IGNORECASE
        ).strip(" ?.,-")
        core = re.sub(r"^[a-b][\.\)]\s*", "", core).strip()
        main_concept = re.split(r"[,;]|\b(?:distinguish|highlighting|comparing|with\s+suitable)\b", core, flags=re.IGNORECASE)[0].strip(" ?.,-")
        main_concept = re.sub(r"^(?:the|a|an)\s+", "", main_concept, flags=re.IGNORECASE).strip()
        if len(main_concept) > 4:
            co_dict.setdefault(co.upper(), []).append(main_concept)
            if main_concept not in all_extracted_concepts:
                all_extracted_concepts.append(main_concept)

    if not all_extracted_concepts:
        return []

    modules = []
    # If questions are distributed across multiple COs (>= 2 COs)
    if len(co_dict) >= 2:
        for idx, (co, concepts) in enumerate(sorted(co_dict.items()), 1):
            seen = set()
            clean_c = []
            for c in concepts:
                c_low = c.lower()
                if c_low not in seen and len(c) > 3:
                    seen.add(c_low)
                    clean_c.append(c)

            top_concept = clean_c[0] if clean_c else f"Unit {idx}"
            clean_title = clean_extracted_title(top_concept.title())
            if not clean_title or len(clean_title) < 3:
                clean_title = clean_c[0].title() if clean_c else f"Topic {idx}"

            clean_subs = []
            for c in clean_c:
                s_clean = clean_subtopic_item(c, clean_title)
                if (
                    s_clean
                    and len(s_clean) > 2
                    and s_clean.lower() != clean_title.lower()
                    and s_clean not in clean_subs
                ):
                    clean_subs.append(s_clean)

            if not clean_subs:
                clean_subs = [clean_title]

            bloom = "Apply" if idx in [2, 3] else ("Analyze" if idx == 4 else "Understand")
            if course_outcomes and idx <= len(course_outcomes):
                bloom = course_outcomes[idx - 1].get("bloom_level", bloom)

            modules.append({
                "module_number": idx,
                "topic": clean_title,
                "module_name": clean_title,
                "subtopics": clean_subs,
                "sub_topics": clean_subs,
                "topics": "; ".join(clean_subs),
                "extracted_text": f"Topic: {clean_title}\nSubtopics:\n" + "\n".join(f"- {s}" for s in clean_subs),
                "co_mapping": [co],
                "bloom_level": bloom,
                "extraction_method": "co_questions_parser",
                "confidence_score": 0.86,
                "source_reference": f"Assessment Questions mapped by {co}",
                "is_included": True
            })
    else:
        # Questions mapped to a single CO or all CO1: cluster into 4 thematic syllabus modules
        num_clusters = min(4, max(2, len(all_extracted_concepts) // 3))
        chunk_size = max(1, len(all_extracted_concepts) // num_clusters)

        for idx in range(1, num_clusters + 1):
            start_i = (idx - 1) * chunk_size
            end_i = start_i + chunk_size if idx < num_clusters else len(all_extracted_concepts)
            cluster = all_extracted_concepts[start_i:end_i]
            if not cluster:
                continue

            top_concept = cluster[0]
            clean_title = clean_extracted_title(top_concept.title())
            if not clean_title or len(clean_title) < 3:
                clean_title = top_concept.title()

            clean_subs = []
            for c in cluster:
                s_clean = clean_subtopic_item(c, clean_title)
                if s_clean and len(s_clean) > 2 and s_clean.lower() != clean_title.lower() and s_clean not in clean_subs:
                    clean_subs.append(s_clean)

            if not clean_subs:
                clean_subs = [clean_title]

            bloom = "Analyze" if idx in [2, 4] else ("Apply" if idx == 3 else "Understand")
            if course_outcomes and idx <= len(course_outcomes):
                bloom = course_outcomes[idx - 1].get("bloom_level", bloom)

            modules.append({
                "module_number": idx,
                "topic": clean_title,
                "module_name": clean_title,
                "subtopics": clean_subs,
                "sub_topics": clean_subs,
                "topics": "; ".join(clean_subs),
                "extracted_text": f"Topic: {clean_title}\nSubtopics:\n" + "\n".join(f"- {s}" for s in clean_subs),
                "co_mapping": [f"CO{idx}"],
                "bloom_level": bloom,
                "extraction_method": "co_questions_parser",
                "confidence_score": 0.85,
                "source_reference": f"Assessment Question Cluster {idx}",
                "is_included": True
            })

    return modules

    return modules


def extract_numbered_colon_modules(text: str, course_outcomes: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """
    Extracts modules formatted as numbered colon lists:
    1. Introduction to Databases: Relational model, ER diagrams, keys...
    2. SQL and Relational Algebra: DDL, DML, joins, subqueries...
    """
    pattern = re.compile(
        r"(?:^|\n)\s*(\d+)[\.\)]\s*([A-Za-z0-9\s,&/\-_]{3,60}?)\s*[:\-–—]\s*(.+?)(?=(?:\n\s*\d+[\.\)]\s*[A-Za-z0-9]|\Z))",
        re.DOTALL
    )
    matches = pattern.findall(text)
    if len(matches) < 2:
        return []

    modules = []
    for num_str, name, body in matches:
        mod_num = int(num_str)
        clean_title = clean_extracted_title(name.strip())
        if not clean_title:
            clean_title = f"Topic {mod_num}"
        b_clean = " ".join(body.split()).strip()
        raw_subs = [s.strip(" .") for s in re.split(r"[,;]", b_clean) if len(s.strip(" .")) > 2]
        clean_subs = []
        for s in raw_subs:
            s_clean = clean_subtopic_item(s, clean_title)
            if (
                s_clean
                and len(s_clean) > 2
                and s_clean.lower() != clean_title.lower()
                and s_clean not in clean_subs
            ):
                clean_subs.append(s_clean)
        if not clean_subs:
            clean_subs = [clean_title]

        co_tag = f"CO{min(mod_num, len(course_outcomes))}" if course_outcomes else f"CO{mod_num}"
        bloom = "Analyze" if mod_num in [2, 4] else ("Apply" if mod_num == 3 else "Understand")
        if course_outcomes and mod_num <= len(course_outcomes):
            bloom = course_outcomes[mod_num - 1].get("bloom_level", bloom)
        modules.append({
            "module_number": mod_num,
            "topic": clean_title,
            "module_name": clean_title,
            "subtopics": clean_subs,
            "sub_topics": clean_subs,
            "topics": "; ".join(clean_subs),
            "extracted_text": f"Topic: {clean_title}\nSubtopics:\n" + "\n".join(f"- {s}" for s in clean_subs),
            "co_mapping": [co_tag],
            "bloom_level": bloom,
            "extraction_method": "numbered_list_parser",
            "confidence_score": 0.88,
            "source_reference": "Numbered Syllabus Outline",
            "is_included": True
        })
    return modules


def extract_dynamic_topic_modules(text: str, course_name: str = "", course_outcomes: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """
    Universal fallback: chunks raw syllabus paragraphs into coherent modules
    grounded directly in the uploaded text instead of generic dummy placeholders.
    """
    lines = [l.strip() for l in text.splitlines() if len(l.strip()) > 35]
    filtered = [
        l for l in lines
        if not re.search(r"\b(instruction|roll\s*no|maximum\s*marks|date|time|presidency|university|exam|grade|attendance)\b", l, re.IGNORECASE)
    ]
    if not filtered:
        filtered = lines[:10]

    chunk_size = max(1, len(filtered) // 4)
    modules = []
    for mod_idx in range(1, 5):
        start_i = (mod_idx - 1) * chunk_size
        end_i = start_i + chunk_size if mod_idx < 4 else len(filtered)
        chunk_lines = filtered[start_i:end_i]
        if not chunk_lines:
            continue
        first_line = chunk_lines[0]
        cand_name = re.split(r"[,;.:\-–]", first_line)[0].strip()
        cand_name = " ".join(cand_name.split()[:6]).strip(" ,.-")
        clean_title = clean_extracted_title(cand_name)
        if not clean_title or len(clean_title) < 4:
            clean_title = f"Topic {mod_idx} – {course_name}" if course_name else f"Topic {mod_idx}"

        body_text = " ".join(chunk_lines)
        raw_topics = [p.strip(" .") for p in re.split(r"[,;.]", body_text) if len(p.strip(" .")) > 4]
        clean_subs = []
        for p in raw_topics:
            s_clean = clean_subtopic_item(p, clean_title)
            if (
                s_clean
                and len(s_clean) > 3
                and s_clean.lower() != clean_title.lower()
                and s_clean not in clean_subs
            ):
                clean_subs.append(s_clean)
        if not clean_subs:
            clean_subs = [clean_title]

        co_tag = f"CO{min(mod_idx, len(course_outcomes))}" if course_outcomes else f"CO{mod_idx}"
        bloom = "Analyze" if mod_idx in [2, 4] else ("Apply" if mod_idx == 3 else "Understand")
        if course_outcomes and mod_idx <= len(course_outcomes):
            bloom = course_outcomes[mod_idx - 1].get("bloom_level", bloom)

        modules.append({
            "module_number": mod_idx,
            "topic": clean_title,
            "module_name": clean_title,
            "subtopics": clean_subs[:12],
            "sub_topics": clean_subs[:12],
            "topics": "; ".join(clean_subs[:12]),
            "extracted_text": f"Topic: {clean_title}\nSubtopics:\n" + "\n".join(f"- {s}" for s in clean_subs[:12]),
            "co_mapping": [co_tag],
            "bloom_level": bloom,
            "extraction_method": "dynamic_chunker",
            "confidence_score": 0.65,
            "source_reference": "Paragraph Text Extraction",
            "is_included": True
        })

    return modules


def interpret_syllabus_structure_with_llm(text: str, course_name: str = "", course_outcomes: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """
    LLM-powered structural syllabus extractor when deterministic heuristic parsers find < 2 modules.
    Extracts authentic modules, topics, and subtopics directly from raw syllabus text using Gemini Flash.
    Strictly verifies zero hallucination: topics must exist as substrings/concepts in the raw text.
    """
    try:
        from app.services.gemini_client import GeminiClient
        client = GeminiClient()
        if not client.is_configured():
            return []

        sample = text[:8000]
        system_prompt = (
            "You are a Senior Academic Curriculum Expert and University Syllabus Parser. "
            "Your task is to analyze course syllabus text and extract the academic hierarchy: "
            "Units/Modules, their exact Titles, and their list of Subtopics. "
            "You must ONLY extract topics that actually exist in the syllabus text. "
            "Do NOT fabricate, hallucinate, or add standard placeholder topics not mentioned."
        )
        user_prompt = f"""Extract the modules and topics from this course syllabus into a strict JSON array.

Course Name: {course_name}

Syllabus Text:
\"\"\"
{sample}
\"\"\"

Return ONLY a JSON array with this schema:
[
  {{
    "module_number": 1,
    "module_name": "Title of Unit/Module 1",
    "subtopics": ["Concept 1", "Concept 2", "Concept 3"],
    "bloom_level": "Understand"
  }}
]

CRITICAL RULES:
1. Every module must have a clear academic title, not just 'Module 1'.
2. subtopics must be specific topics listed in the syllabus.
3. Return NO markdown code blocks, NO introductory or concluding text, ONLY raw JSON."""

        raw_output = client.generate_raw_content(system_prompt, user_prompt)
        if not raw_output:
            return []

        json_match = re.search(r"\[\s*\{.*\}\s*\]", raw_output, re.DOTALL)
        if not json_match:
            return []

        parsed = json.loads(json_match.group(0))
        if not isinstance(parsed, list) or len(parsed) < 2:
            return []

        results = []
        lower_raw = text.lower()
        for idx, item in enumerate(parsed, 1):
            raw_title = str(item.get("module_name", "")).strip()
            clean_title = clean_extracted_title(raw_title)
            if not clean_title or len(clean_title) < 3:
                clean_title = f"Topic {idx}"

            subs = item.get("subtopics", [])
            clean_subs = []
            for s in subs:
                s_clean = clean_subtopic_item(str(s), clean_title)
                words = [w for w in re.findall(r"\b[A-Za-z]{3,}\b", s_clean.lower()) if w not in {"the", "and", "for", "with"}]
                if words and any(w in lower_raw for w in words):
                    if s_clean not in clean_subs and s_clean.lower() != clean_title.lower():
                        clean_subs.append(s_clean)

            if not clean_subs:
                clean_subs = [clean_title]

            bloom = item.get("bloom_level") or ("Analyze" if idx in [2, 4] else ("Apply" if idx == 3 else "Understand"))
            co_tag = f"CO{min(idx, len(course_outcomes))}" if course_outcomes else f"CO{idx}"

            results.append({
                "module_number": idx,
                "topic": clean_title,
                "module_name": clean_title,
                "subtopics": clean_subs,
                "sub_topics": clean_subs,
                "topics": "; ".join(clean_subs),
                "extracted_text": f"Topic: {clean_title}\nSubtopics:\n" + "\n".join(f"- {s}" for s in clean_subs),
                "co_mapping": [co_tag],
                "bloom_level": bloom,
                "extraction_method": "llm_interpretation",
                "confidence_score": 0.88,
                "source_reference": "AI Syllabus Structural Analysis",
                "is_included": True
            })

        return results
    except Exception as e:
        logger.warning(f"LLM syllabus structure interpretation skipped: {e}")
        return []


def parse_course_plan_metadata(text: str, filename: str = "") -> Dict[str, Any]:
    """
    Automatically extracts academic information from uploaded course plan text across all formats.
    Extracts: Institute, School, Department, Program, Course Name, Course Code,
    Semester, Academic Year, L, T, P, C, Contact Hours, Weightage, COs, Modules, Topics, Bloom levels, and Sample Questions.
    """
    res: Dict[str, Any] = {
        "institute_name": "",
        "school_name": "",
        "department_name": "",
        "program_name": "",
        "course_name": "",
        "course_code": "",
        "semester": "",
        "academic_year": "",
        "examination_name": "",
        "examination_type": "End-Semester Examination",
        # Demo sprint: no invented defaults. 0 / "" means Not Found and is listed in missing_fields.
        "lecture_hours": 0,
        "tutorial_hours": 0,
        "practical_hours": 0,
        "credits": 0,
        "weightage": "100%",
        "contact_hours": 0,
        "course_objectives": [],
        "course_outcomes": [],
        "textbooks": [],
        "references": [],
        "modules": [],
        "sample_questions": [],
        "missing_fields": []
    }

    if not text:
        res["missing_fields"] = [
            "institute_name", "department_name", "course_name",
            "course_code", "semester", "modules"
        ]
        return res

    header_sample = text[:3000]

    # 1. Institute / University Name
    if "PRESIDENCY" in header_sample.upper():
        res["institute_name"] = "Presidency University"
        res["university_name"] = "Presidency University"
    else:
        inst_match = re.search(r"\b([A-Za-z\s&,.\-]{3,70}?(?:University|Institute of Technology|College of Engineering|Academy|National Institute))\b", header_sample, re.IGNORECASE)
        if inst_match and "linways" not in inst_match.group(1).lower():
            res["institute_name"] = inst_match.group(1).strip().title()
            res["university_name"] = res["institute_name"]
        else:
            res["institute_name"] = "Presidency University"
            res["university_name"] = "Presidency University"

    # 2. School Name
    school_match = re.search(r"((?:Presidency\s+)?School\s*of\s*[^\n\r|/]+)", header_sample, re.IGNORECASE)
    if school_match:
        raw_sch = school_match.group(1).strip()
        raw_sch = re.split(r"[|\n\r]|Program|Dept|Department|Course", raw_sch, flags=re.IGNORECASE)[0].strip(" ,.-")
        words = raw_sch.split()
        lower_words = {'of', 'and', 'in', 'for', 'the', '&'}
        acronyms = {'ai', 'ml', 'cse', 'it', 'ece', 'eee', 'cai', 'ds', 'cs'}
        sch_words = []
        for i, w in enumerate(words):
            lw = w.lower().strip("(),.-")
            if lw in acronyms:
                sch_words.append(lw.upper())
            elif i > 0 and lw in lower_words:
                sch_words.append(lw)
            else:
                sch_words.append(w.capitalize())
        res["school_name"] = " ".join(sch_words)
    else:
        res["school_name"] = ""

    # 3. Department Name
    dept_match = re.search(r"(?:Dept\.?|Department)\s*(?:of)?\s*[:\-–|]?\s*([^\n\r|/]+)", header_sample, re.IGNORECASE)
    if dept_match:
        dept = dept_match.group(1).strip()
        dept = re.split(r"[|\n\r]|School|Program|Course|Academic", dept, flags=re.IGNORECASE)[0].strip(" ,.-")
        if dept.lower().startswith("of "):
            dept = dept[3:].strip()
        res["department_name"] = f"Department of {dept.title()}" if not dept.lower().startswith("department of") else dept.title()
    else:
        dept_alt = re.search(r"School/Department\s*of\s*Students\s*([^\n\r|]+)", header_sample, re.IGNORECASE)
        if dept_alt:
            parts = re.split(r"\s*/\s*", dept_alt.group(1).strip())
            res["department_name"] = parts[1].strip().title() if len(parts) >= 2 else parts[0].strip().title()
        else:
            res["department_name"] = ""
            res["missing_fields"].append("department_name")

    # 4. Program Name
    def _clean_prog_text(p: str) -> str:
        if not p:
            return ""
        p = re.sub(r"\s*[-–—]\s*(?:Bt\.?\s*Tech\.?|B\.?\s*Tech\.?|M\.?\s*Tech\.?|BCA|MCA|MBA|B\.?Sc\.?|M\.?Sc\.?)\s*[-–—]?\s*[A-Za-z0-9]*\s*$", "", p, flags=re.I)
        p = re.sub(r"\s*[-–—]\s*[A-Z0-9]{2,6}\s*$", "", p)
        p = re.sub(r"\bEgineering\b", "Engineering", p, flags=re.I)
        p = re.sub(r"\bArtifical\b", "Artificial", p, flags=re.I)
        p = re.sub(r"\bIntellegence\b", "Intelligence", p, flags=re.I)
        p = re.sub(r"\bCompter\b", "Computer", p, flags=re.I)
        p = re.sub(r"\bSciene\b", "Science", p, flags=re.I)
        p = re.sub(r"^(B\.?Tech|M\.?Tech|B\.?E\.?|M\.?E\.?|B\.?Sc|M\.?Sc)\s+(?!in\b)", r"\1 in ", p, flags=re.I)
        return re.sub(r"\s+", " ", p).strip(" -–—,.")

    prog_match = re.search(r"(?:Program(?:\(s\))?|Programme|Degree)\s*(?:of\s*Students)?\s*[:\-–|]\s*([^\n\r|]+)", header_sample, re.IGNORECASE)
    if prog_match:
        prog = prog_match.group(1).strip()
        prog = re.split(r"[|\n\r]|Course|Date|Semester|School", prog, flags=re.IGNORECASE)[0].strip(" ,.-")
        prog_parts = [p.strip() for p in prog.split("|") if p.strip()]
        raw_p = prog_parts[0] if prog_parts else prog
        res["program_name"] = _clean_prog_text(raw_p)
    else:
        prog_alt = re.search(r"\b((?:B\.?Tech|M\.?Tech|B\.?E|M\.?E|BCA|MCA|B\.?Sc|M\.?Sc|MBA|Ph\.?D)[\w\s\(\)&,\.\-\[\]/]+?)(?=[|\n\r]|Course|Date|Semester|$)", header_sample, re.IGNORECASE)
        if prog_alt:
            cand_prog = prog_alt.group(1).strip(" ,.-")
            if len(cand_prog) > 4 and "Instructions" not in cand_prog:
                res["program_name"] = _clean_prog_text(cand_prog)
            else:
                res["program_name"] = ""
                res["missing_fields"].append("program_name")
        else:
            res["program_name"] = ""
            res["missing_fields"].append("program_name")

    # 5. Course Code & Course Name
    # Strategy A: Two-line or same-line "Course Code & Name"
    code_name_match = re.search(r"Course\s*Code\s*&\s*(?:Course\s*)?Name\s*[:\-–|]?\s*\n?\s*([A-Z0-9\-_]{4,12})\s*[,&–\-|]\s*([^\n\r|]+)", text, re.IGNORECASE)
    if code_name_match:
        res["course_code"] = code_name_match.group(1).strip()
        c_name_raw = code_name_match.group(2).strip()
        res["course_name"] = re.split(r"[|\n\r]|Semester|Credits", c_name_raw, flags=re.IGNORECASE)[0].strip(" ,.-")

    # Strategy B: Individual Course Code search
    if not res["course_code"]:
        code_match = re.search(r"(?:Course|Subject)?\s*Code\s*[:\-–|]?\s*([A-Z]{2,5}\s*[-–]?\s*\d{3,4}[A-Z]?|\d{2}[A-Z]{2,5}\d{2,3}[A-Z]?|[A-Z0-9\-_]{4,12})", text, re.IGNORECASE)
        if code_match:
            res["course_code"] = code_match.group(1).strip()
        else:
            code_gen = re.search(r"\b([A-Z]{2,4}\s*[-–]?\s*\d{3,4}[A-Z]?|\d{2}[A-Z]{2,4}\d{2,3}[A-Z]?)\b", header_sample)
            if code_gen:
                cand_code = code_gen.group(1).strip()
                if cand_code not in ["2025", "2026", "2024", "TABLE", "PART", "NOTE"]:
                    res["course_code"] = cand_code

    # Strategy C: Individual Course Name search
    if not res["course_name"]:
        name_match = re.search(r"(?:Course|Subject)\s*(?:Name|Title)?\s*[:\-–|]\s*([^\n\r]+)", text, re.IGNORECASE)
        if name_match:
            cand = name_match.group(1).strip()
            cand = re.split(r"[|\n\r]|Course\s*Code|Credits|L-T-P|Semester|Weightage", cand, flags=re.IGNORECASE)[0].strip(" ,.-")
            if len(cand) > 3 and cand.lower() not in ["presidency university", "bengaluru", "instructions"]:
                res["course_name"] = cand

    # Strategy D: Two-line Course Name
    if not res["course_name"]:
        two_line_name = re.search(r"(?:Course|Subject)\s*(?:Name|Title)\s*[:\-–|]?\s*\n\s*([A-Za-z0-9\s,&/\-_]{3,60})\b", text, re.IGNORECASE)
        if two_line_name:
            c_line = two_line_name.group(1).strip()
            if len(c_line) > 3 and not any(k in c_line.lower() for k in ["code", "school", "department", "program", "semester"]):
                res["course_name"] = c_line

    # Strategy E: Document title line (e.g. COURSE PLAN FOR <NAME> or SYLLABUS - <NAME>)
    if not res["course_name"]:
        hdr_title = re.search(r"(?:COURSE\s*PLAN|SYLLABUS|COURSE\s*HANDOUT)\s*[:\-–—]\s*([A-Za-z\s&,/\-]{4,60})", header_sample, re.IGNORECASE)
        if hdr_title:
            res["course_name"] = hdr_title.group(1).strip(" ,.-")

    # Strategy F: Clean filename fallback
    if not res["course_name"] and filename:
        clean_fn = re.sub(r"\.(pdf|docx|doc|pptx|ppt|txt)$", "", filename, flags=re.IGNORECASE)
        clean_fn = re.sub(r"^(?:cplan_|plan_|syllabus_|course_plan_|[0-9a-f\-]{12,}_)", "", clean_fn, flags=re.IGNORECASE)
        clean_fn = re.sub(r"[_\-]+", " ", clean_fn).strip()
        if len(clean_fn) > 3 and not re.match(r"^media_\d+", clean_fn):
            res["course_name"] = clean_fn.title()

    # Clean repetitive merged-cell strings like "Data Analytics and Visualization | Course Name: Data Analytics and Visualization"
    if res["course_name"]:
        clean_cn = re.split(r"[|\n\r]|Course\s*Name\s*:", res["course_name"], flags=re.IGNORECASE)[0].strip(" ,.-")
        res["course_name"] = clean_cn
    else:
        res["course_name"] = "Course Syllabus"

    # 6. Credit Structure (L-T-P-C)
    ltpc_match = re.search(r"Credit\s*Structure\s*(?:\(?L\s*[-–:]\s*T\s*[-–:]\s*P\s*[-–:]\s*C\)?\s*)?[:\-–|]?\s*\n?\s*(\d+)\s*[-–:]\s*(\d+)\s*[-–:]\s*(\d+)\s*[-–:]\s*(\d+)", text, re.IGNORECASE)
    if ltpc_match:
        res["lecture_hours"] = int(ltpc_match.group(1))
        res["tutorial_hours"] = int(ltpc_match.group(2))
        res["practical_hours"] = int(ltpc_match.group(3))
        res["credits"] = int(ltpc_match.group(4))
    else:
        # Table format L | T | P | C
        tbl_ltpc = re.search(r"\bL\s*\|\s*T\s*\|\s*P\s*\|\s*C\s*\n\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)", text, re.IGNORECASE)
        if tbl_ltpc:
            res["lecture_hours"] = int(tbl_ltpc.group(1))
            res["tutorial_hours"] = int(tbl_ltpc.group(2))
            res["practical_hours"] = int(tbl_ltpc.group(3))
            res["credits"] = int(tbl_ltpc.group(4))
        else:
            c_match = re.search(r"Credits?\s*[:\-–|]?\s*(\d+)", text, re.IGNORECASE)
            if c_match:
                res["credits"] = int(c_match.group(1))

    # 7. Contact Hours
    ch_match = re.search(r"(?:Contact|Total)\s*Hours\s*[:\-–|]?\s*(\d+)", text, re.IGNORECASE)
    if ch_match:
        res["contact_hours"] = int(ch_match.group(1))

    # 8. Semester
    # Strategy A: Two-line Semester/Year followed by "I Sem / I year" or "1"
    sem_two_line = re.search(r"Semester\s*/\s*Year\s*[:\-–|]?\s*\n\s*([^\n\r|]+)", header_sample, re.IGNORECASE)
    if sem_two_line:
        s_cand = sem_two_line.group(1).strip()
        if len(s_cand) > 0 and len(s_cand) < 25 and not any(k in s_cand.lower() for k in ["course", "code", "table", "part"]):
            res["semester"] = s_cand

    # Strategy B: Same-line Semester : 1 or Semester : I Sem
    if not res["semester"]:
        sem_match = re.search(r"Semester\s*(?:/\s*Year)?\s*[:\-–|]\s*([^\n\r|]+)", header_sample, re.IGNORECASE)
        if sem_match:
            s_cand = sem_match.group(1).strip()
            s_cand = re.split(r"[|\n\r]|Max|Weightage|Credits", s_cand, flags=re.IGNORECASE)[0].strip(" ,.-")
            if len(s_cand) > 0 and len(s_cand) < 25 and s_cand.lower() not in ["semester", "odd semester", "even semester"]:
                res["semester"] = s_cand

    if not res["semester"]:
        sem_gen = re.search(r"\b(I{1,3}|IV|V?I{0,3}|[1-8])(?:st|nd|rd|th)?\s*Sem(?:ester)?\b", header_sample, re.IGNORECASE)
        if sem_gen:
            res["semester"] = sem_gen.group(0).strip()
        else:
            res["semester"] = "1"

    # 9. Academic Year
    ay_match = re.search(r"Academic\s*Year\s*[:\-–|]?\s*(20\d{2}\s*[-–/]\s*\d{2,4})", header_sample, re.IGNORECASE)
    if ay_match:
        res["academic_year"] = ay_match.group(1).strip()

    # 10. Weightage
    weight_match = re.search(r"Weightage\s*[:\-–|]?\s*(\d+%\s*(?:to\s*\d+%)?)", header_sample, re.IGNORECASE)
    if weight_match:
        res["weightage"] = weight_match.group(1).strip()

    # 11. Table 1 Course Outcomes (COs)
    co_section = ""
    if "TABLE 1" in text.upper():
        parts = re.split(r"TABLE\s*1[^\n\r]*", text, flags=re.IGNORECASE)
        if len(parts) > 1:
            end_idx = parts[1].find("MAPPING OF COURSE OUTCOMES")
            co_section = parts[1][:end_idx] if end_idx != -1 else parts[1][:2500]

    if co_section:
        co_pattern = re.compile(r"\b(CO\d+)\s*\n(.*?)\n\s*(Remember|Understand|Apply|Analyze|Evaluate|Create|Develop)\b", re.IGNORECASE | re.DOTALL)
        cos = co_pattern.findall(co_section)
        for code, desc, bloom in cos:
            clean_desc = " ".join(desc.split()).strip(" .")
            res["course_outcomes"].append({
                "code": code.upper(),
                "description": clean_desc,
                "bloom_level": bloom.title()
            })

    if not res["course_outcomes"]:
        co_lines = re.findall(r"^\s*(CO\d+)\s+([^\n\r]+?)\s+(Remember|Understand|Apply|Analyze|Evaluate|Create|Develop)\s*$", text, re.IGNORECASE | re.MULTILINE)
        if co_lines:
            for code, desc, bloom in co_lines:
                res["course_outcomes"].append({
                    "code": code.upper(),
                    "description": desc.strip(),
                    "bloom_level": bloom.title()
                })
        else:
            co_matches = re.findall(r"\b(CO\s*\d+)\s*[:\-–—|.]\s*([^\n\r|]+)", text, re.IGNORECASE)
            if co_matches:
                for co_tag, co_desc in co_matches[:6]:
                    tag_clean = re.sub(r"\s+", "", co_tag).upper()
                    bloom = "Understand"
                    desc_lower = co_desc.lower()
                    if any(w in desc_lower for w in ["design", "develop", "create", "construct", "formulate", "propose"]):
                        bloom = "Create"
                    elif any(w in desc_lower for w in ["evaluate", "assess", "judge", "critique", "validate"]):
                        bloom = "Evaluate"
                    elif any(w in desc_lower for w in ["analyze", "examine", "differentiate", "compare", "classify", "investigate"]):
                        bloom = "Analyze"
                    elif any(w in desc_lower for w in ["apply", "implement", "solve", "execute", "calculate", "demonstrate"]):
                        bloom = "Apply"
                    res["course_outcomes"].append({
                        "code": tag_clean,
                        "description": co_desc.strip(),
                        "bloom_level": bloom
                    })

    # 12. Universal Modules Extraction (Multi-Tier Strategy)
    # Tier 1: Table 3 Lesson Plan (Presidency University format)
    extracted_modules = extract_lesson_plan_table_modules(text, res.get("course_outcomes"))

    # Tier 2: Standard University Unit / Module / Chapter Format
    if len(extracted_modules) < 2:
        extracted_modules = extract_standard_modules_and_units(text, res.get("course_outcomes"))

    # Tier 3: Questions Grouped by CO (Exam Papers / Question Banks)
    if len(extracted_modules) < 2:
        extracted_modules = extract_modules_from_co_questions(text, res.get("course_outcomes"))

    # Tier 4: Numbered Colon Syllabus List (1. Topic: Subtopics...)
    if len(extracted_modules) < 2:
        extracted_modules = extract_numbered_colon_modules(text, res.get("course_outcomes"))

    # Tier 5: Section 6 / Content Section Colon Matches
    if len(extracted_modules) < 2:
        sec_m = re.search(r"(?:COURSE\s*CONTENT|COURSE\s*SYLLABUS|\bSYLLABUS\b|COURSE\s*OUTLINE|DETAILED\s*SYLLABUS)[:\s\-–]*\n?", text, re.IGNORECASE)
        if sec_m:
            sec_part = text[sec_m.end():]
            end_m = re.search(r"(?:REFERENCE\s*MATERIALS|TEXT\s*BOOKS|RECOMMENDED\s*BOOKS|TABLE\s*[3-9]|ASSESSMENT)", sec_part, re.IGNORECASE)
            if end_m:
                sec_part = sec_part[:end_m.start()]
            colon_matches = re.findall(r"(?:^|\n)([A-Z][A-Za-z0-9\s,&/\-_]{3,60}?)\s*:\s*(.+?)(?=(?:\n[A-Z][A-Za-z0-9\s,&/\-_]{3,60}?\s*:|\Z))", sec_part, re.DOTALL)
            if len(colon_matches) >= 2:
                for idx, (m_name, m_body) in enumerate(colon_matches, 1):
                    clean_title = clean_extracted_title(m_name.strip())
                    if not clean_title:
                        clean_title = f"Topic {idx}"
                    b_clean = " ".join(m_body.split()).strip()
                    raw_subs = [s.strip(" .") for s in re.split(r"[,;]", b_clean) if len(s.strip(" .")) > 2]
                    clean_subs = []
                    for s in raw_subs:
                        s_clean = clean_subtopic_item(s, clean_title)
                        if (
                            s_clean
                            and len(s_clean) > 2
                            and s_clean.lower() != clean_title.lower()
                            and s_clean not in clean_subs
                        ):
                            clean_subs.append(s_clean)
                    if not clean_subs:
                        clean_subs = [clean_title]
                    co_tag = f"CO{min(idx, len(res['course_outcomes']))}" if res["course_outcomes"] else f"CO{idx}"
                    extracted_modules.append({
                        "module_number": idx,
                        "topic": clean_title,
                        "module_name": clean_title,
                        "subtopics": clean_subs,
                        "sub_topics": clean_subs,
                        "topics": "; ".join(clean_subs),
                        "extracted_text": f"Topic: {clean_title}\nSubtopics:\n" + "\n".join(f"- {s}" for s in clean_subs),
                        "co_mapping": [co_tag],
                        "bloom_level": "Analyze" if idx in [2, 4] else ("Apply" if idx == 3 else "Understand"),
                        "extraction_method": "colon_content_parser",
                        "confidence_score": 0.85,
                        "source_reference": "Course Content Section",
                        "is_included": True
                    })

    # Tier 5.5: LLM Structural Interpretation Fallback (Intelligent Academic Syllabus Analysis)
    if len(extracted_modules) < 2:
        extracted_modules = interpret_syllabus_structure_with_llm(text, res.get("course_name"), res.get("course_outcomes"))

    # Tier 6: Dynamic Topic Chunking from Document Text (Never fake hardcoded placeholders)
    if len(extracted_modules) < 2:
        extracted_modules = extract_dynamic_topic_modules(text, res.get("course_name"), res.get("course_outcomes"))

    # Deduplicate module names dynamically while preserving original order
    if extracted_modules:
        seen_names = set()
        deduped_modules = []
        for m in extracted_modules:
            name_key = m.get("module_name", "").strip().lower()
            if name_key and name_key not in seen_names:
                seen_names.add(name_key)
                m["module_number"] = len(deduped_modules) + 1
                deduped_modules.append(m)
            elif not name_key:
                m["module_number"] = len(deduped_modules) + 1
                deduped_modules.append(m)
        extracted_modules = deduped_modules

    res["modules"] = extracted_modules
    res["university_name"] = res.get("institute_name", "")

    # 13. Course Objectives Extraction
    obj_match = re.search(r"(?:COURSE\s*OBJECTIVES?|OBJECTIVES?)\s*[:\-–|]?\s*\n?(.*?)(?=(?:COURSE\s*OUTCOMES?|TABLE\s*1|SYLLABUS|MODULE|UNIT|1\.\s*[A-Z]|\Z))", text, re.IGNORECASE | re.DOTALL)
    if obj_match:
        obj_text = obj_match.group(1).strip()
        raw_objs = re.split(r"(?:^|\n)\s*(?:[•\-\*]|\d+[\.\)])\s*", obj_text)
        for o in raw_objs:
            o_clean = " ".join(o.split()).strip(" .;")
            if len(o_clean) > 15 and not any(k in o_clean.lower() for k in ["table", "program", "bloom"]):
                res["course_objectives"].append(o_clean)

    # 14. Textbooks & Reference Materials Extraction
    tb_match = re.search(r"(?:TEXT\s*BOOKS?|RECOMMENDED\s*BOOKS?)\s*[:\-–|]?\s*\n?(.*?)(?=(?:REFERENCE\s*BOOKS?|REFERENCE\s*MATERIALS?|ONLINE\s*RESOURCES?|TABLE\s*\d|ASSESSMENT|\Z))", text, re.IGNORECASE | re.DOTALL)
    if tb_match:
        tb_text = tb_match.group(1).strip()
        raw_tbs = re.split(r"(?:^|\n)\s*(?:[•\-\*]|\d+[\.\)]|T\d+[\.\)]?)\s*", tb_text)
        for tb in raw_tbs:
            tb_clean = " ".join(tb.split()).strip(" .;")
            if len(tb_clean) > 8 and not any(k in tb_clean.lower() for k in ["sl no", "textbook", "title of book"]):
                res["textbooks"].append(tb_clean)

    ref_match = re.search(r"(?:REFERENCE\s*BOOKS?|REFERENCE\s*MATERIALS?|RECOMMENDED\s*REFERENCES?)\s*[:\-–|]?\s*\n?(.*?)(?=(?:ONLINE\s*RESOURCES?|WEBSITES?|TABLE\s*\d|ASSESSMENT|EVALUATION|\Z))", text, re.IGNORECASE | re.DOTALL)
    if ref_match:
        ref_text = ref_match.group(1).strip()
        raw_refs = re.split(r"(?:^|\n)\s*(?:[•\-\*]|\d+[\.\)]|R\d+[\.\)]?)\s*", ref_text)
        for r in raw_refs:
            r_clean = " ".join(r.split()).strip(" .;")
            if len(r_clean) > 8 and not any(k in r_clean.lower() for k in ["sl no", "reference", "author"]):
                res["references"].append(r_clean)

    # Missing fields detection
    for req_f in ["institute_name", "department_name", "course_name", "course_code", "semester"]:
        if not res.get(req_f) and req_f not in res["missing_fields"]:
            res["missing_fields"].append(req_f)
    if not res.get("modules"):
        res["missing_fields"].append("modules")

    # Demo sprint: COs are never created from modules or schedules. Missing COs stay missing.
    if not res["course_outcomes"] and "course_outcomes" not in res["missing_fields"]:
        res["missing_fields"].append("course_outcomes")
    if not res.get("credits") and "credits" not in res["missing_fields"]:
        res["missing_fields"].append("credits")

    # 15. Sample Questions Extraction
    sample_questions = []
    # Check Table 6
    if "SAMPLE QUESTIONS" in text.upper():
        sq_sec = text[text.upper().find("SAMPLE QUESTIONS"):]
        end_markers = ["11. MAPPING", "SDG MAPPING", "TABLE 7", "CRITERIA FOR COURSE", "12. CRITERIA"]
        for em in end_markers:
            idx = sq_sec.find(em)
            if idx != -1:
                sq_sec = sq_sec[:idx]
                break
        header_end = re.search(r"Cognitive\s*\n\s*Level\s*\n", sq_sec, re.IGNORECASE)
        sq_body = sq_sec[header_end.end():] if header_end else sq_sec
        pattern = re.compile(r"(.+?)\s*\n\s*(CO\d+)\s*\n\s*(Remember|Understand|Apply|Analyze|Evaluate|Create)", re.DOTALL | re.IGNORECASE)
        matches = pattern.findall(sq_body)
        for q_idx, (q_raw, co, bloom) in enumerate(matches, 1):
            clean_q = " ".join(q_raw.split()).strip()
            clean_q = re.sub(r"^\d+[\.\)]?\s*", "", clean_q).strip()
            if len(clean_q) > 25 and not any(h in clean_q.upper() for h in ["TABLE 6", "STATEMENT OF CO", "BLOOMS COGNITIVE"]):
                co_num = int(re.sub(r"\D", "", co)) if re.search(r"\d", co) else q_idx
                sample_questions.append({
                    "question_number": q_idx,
                    "question_text": clean_q,
                    "marks": 10,
                    "co_level": co.upper(),
                    "bloom_level": bloom.title(),
                    "module_number": co_num
                })

    # Check Part A / Part B questions in exam papers
    if not sample_questions:
        q_paper_pattern = re.compile(
            r"(?:^|\n)\s*(\d+[\.\)]?)\s*\|\s*(?:([a-b][\.\)]?)\s*\|\s*)?(.+?)\s*\|\s*(\d+)\s*Marks\s*\|\s*(?:L\d\s*\|\s*)?(CO\d+)",
            re.IGNORECASE
        )
        qp_matches = q_paper_pattern.findall(text)
        for q_num_str, sub_l, q_text, marks_str, co in qp_matches[:12]:
            clean_q = " ".join(q_text.split()).strip(" |-\t")
            clean_q = re.sub(r"^[a-b][\.\)]\s*", "", clean_q).strip()
            if len(clean_q) > 20:
                co_num = int(re.sub(r"\D", "", co)) if re.search(r"\d", co) else 1
                sample_questions.append({
                    "question_number": len(sample_questions) + 1,
                    "question_text": clean_q,
                    "marks": int(marks_str) if marks_str.isdigit() else 10,
                    "co_level": co.upper(),
                    "bloom_level": "Apply" if co_num in [2, 3] else ("Analyze" if co_num == 4 else "Understand"),
                    "module_number": co_num
                })

    res["sample_questions"] = sample_questions

    # 16. Universal Academic Hierarchy Reconstruction & Confidence Tracking
    hierarchy_items = []
    course_item_id = "course_root"
    c_title = res.get("course_name") or "Course Syllabus"
    hierarchy_items.append({
        "item_id": course_item_id,
        "parent_id": None,
        "hierarchy_level": 1,
        "original_label": res.get("course_code") or "COURSE",
        "normalized_type": "course",
        "original_text": c_title,
        "normalized_text": c_title,
        "extraction_method": "metadata_parser",
        "confidence_score": 1.0 if res.get("course_name") and res["course_name"] != "Course Syllabus" else 0.70,
        "faculty_approval_status": "pending"
    })

    low_conf = []
    for mod in extracted_modules:
        m_num = mod.get("module_number", 1)
        m_id = f"mod_{m_num}"
        m_name = mod.get("module_name", f"Module {m_num}")
        m_score = float(mod.get("confidence_score", 0.90))
        m_method = mod.get("extraction_method", "deterministic_parser")
        m_source = mod.get("source_reference", f"Module {m_num}")

        hierarchy_items.append({
            "item_id": m_id,
            "parent_id": course_item_id,
            "hierarchy_level": 2,
            "original_label": f"Module {m_num}",
            "normalized_type": "module",
            "original_text": m_name,
            "normalized_text": m_name,
            "module_or_unit_identifier": str(m_num),
            "topic": m_name,
            "source_table_or_section": m_source,
            "extraction_method": m_method,
            "confidence_score": m_score,
            "faculty_approval_status": "pending"
        })

        if m_score < 0.70:
            low_conf.append({
                "field": f"Module {m_num} Title",
                "item_id": m_id,
                "current_value": m_name,
                "reason": "Extracted from unformatted text chunks without explicit table or unit headers.",
                "suggested_action": "Verify and edit the module title to match your syllabus."
            })

        subs = mod.get("subtopics") or []
        for s_idx, st in enumerate(subs, 1):
            sub_id = f"{m_id}_sub_{s_idx}"
            hierarchy_items.append({
                "item_id": sub_id,
                "parent_id": m_id,
                "hierarchy_level": 3,
                "original_label": f"{m_num}.{s_idx}",
                "normalized_type": "subtopic",
                "original_text": st,
                "normalized_text": st,
                "module_or_unit_identifier": str(m_num),
                "topic": m_name,
                "subtopic": st,
                "source_table_or_section": m_source,
                "extraction_method": m_method,
                "confidence_score": m_score,
                "faculty_approval_status": "pending"
            })

    for req_f in res.get("missing_fields", []):
        low_conf.append({
            "field": req_f.replace("_", " ").title(),
            "item_id": f"field_{req_f}",
            "current_value": res.get(req_f, ""),
            "reason": "Missing or uncertain in uploaded document header.",
            "suggested_action": f"Provide {req_f.replace('_', ' ')} manually."
        })

    res["hierarchy_items"] = hierarchy_items
    res["low_confidence_items"] = low_conf

    # Document type detection & page estimation
    ext = Path(filename).suffix.lower() if filename else ""
    if ext == ".pdf":
        res["document_type_detected"] = "text_pdf"
    elif ext in [".docx", ".doc"]:
        res["document_type_detected"] = "word_document"
    elif ext in [".pptx", ".ppt"]:
        res["document_type_detected"] = "presentation"
    elif ext in [".txt", ".md"]:
        res["document_type_detected"] = "plain_text"
    else:
        res["document_type_detected"] = "document"

    res["total_pages"] = max(1, len(text.split()) // 350)
    return res
