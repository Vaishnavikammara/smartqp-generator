import re
from pathlib import Path
import sys
sys.path.insert(0, str(Path(r"c:\Users\vaishu\Desktop\project\backend")))

from app.services.doc_parser import sanitize_technical_topic, clean_extracted_title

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

print("Testing clean_subtopic_item:")
print("1:", clean_subtopic_item("(histograms, boxplots scatterplots)"))
print("2:", clean_subtopic_item("1(1L + 0T) History and evolution of AI ethics T1, R1"))
print("3:", clean_subtopic_item("Data types and measurement scales (8 Hours)"))
