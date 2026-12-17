"""
Builds synthetic course-plan fixtures in different layouts, each with a golden file.

Layouts covered (E6):
  syn_paragraph_modules.docx   paragraph-based "Module 1:" headings, bullet topics
  syn_unit_roman.docx          "Unit I" style, COs placed after the content, no lesson plan
  syn_dates_refs.docx          content table plus a lesson plan full of dates and a reference list
  syn_merged_cells.docx        merged cells in the course info and content tables, separate content column
  syn_plain.txt                plain text plan
  syn_text.pdf                 text PDF
  syn_scanned.pdf              image-only (scanned) PDF; needs Tesseract for OCR
The content is invented for testing layouts only; it is not academic data for any real course.
"""
import json
from pathlib import Path

from docx import Document
from docx.enum.text import WD_BREAK  # noqa: F401

D = Path(__file__).resolve().parent / "course_plans"

COS = [
    ("CO1", "Describe the basic data structures and their operations."),
    ("CO2", "Apply sorting and searching algorithms to solve problems."),
    ("CO3", "Analyse the time complexity of recursive algorithms."),
    ("CO4", "Design graph algorithms for shortest path problems."),
]
MODULES = [
    ("Linear Data Structures", [("Arrays", ["insertion", "deletion"]), ("Linked Lists", ["singly linked lists", "doubly linked lists"]), ("Stacks and Queues", [])]),
    ("Sorting and Searching", [("Sorting algorithms", ["bubble sort", "merge sort", "quick sort"]), ("Binary search", [])]),
    ("Recursion and Complexity", [("Recurrence relations", []), ("Master theorem", []), ("Asymptotic notation", ["Big O", "Omega", "Theta"])]),
    ("Graph Algorithms", [("Graph representation", ["adjacency matrix", "adjacency list"]), ("Shortest paths", ["Dijkstra", "Bellman-Ford"]), ("Minimum spanning trees", [])]),
]


def topic_line(t, s):
    return f"{t}: {', '.join(s)}" if s else t


def golden(name, details, cos=COS, modules=MODULES, warnings=(), forbidden=(), lab=0, needs=None):
    g = {
        "file": name,
        "details": details,
        "course_outcomes": [{"code": c, "description": d, "bloom_hint": ""} for c, d in cos],
        "modules": [{"number": i, "title": t, "topics": [{"topic": x, "subtopics": s} for x, s in tp]} for i, (t, tp) in enumerate(modules, 1)],
        "forbidden_module_or_topic_terms": list(forbidden),
        "expected_warnings": list(warnings),
        "lab_items": lab,
        "synthetic": True,
    }
    if needs:
        g["requires"] = needs
    (D / (Path(name).stem + ".golden.json")).write_text(json.dumps(g, indent=2), encoding="utf-8")


def info_table(doc, code="CS2101", name="Data Structures and Algorithms"):
    t = doc.add_table(rows=4, cols=2)
    rows = [("Course Code & Name", f"{code} - {name}"), ("Credit Structure (L-T-P-C)", "3-1-0-4"),
            ("Semester", "III"), ("Course In-Charge", "Dr. A. Example")]
    for r, (k, v) in zip(t.rows, rows):
        r.cells[0].text, r.cells[1].text = k, v


DETAILS = {"course_code": "CS2101", "course_name": "Data Structures and Algorithms", "credits": "3-1-0-4",
           "semester": "III", "course_in_charge": "Dr. A. Example"}


def co_table(doc):
    doc.add_paragraph("COURSE OUTCOMES:")
    t = doc.add_table(rows=1 + len(COS), cols=3)
    t.rows[0].cells[0].text, t.rows[0].cells[1].text, t.rows[0].cells[2].text = "CO Number", "Statement of CO", "Bloom Level"
    for r, (c, d) in zip(t.rows[1:], COS):
        r.cells[0].text, r.cells[1].text, r.cells[2].text = c, d, "Apply"


def make_paragraph_modules():
    doc = Document()
    doc.add_paragraph("Example University")
    doc.add_paragraph("Department of Computer Science")
    info_table(doc)
    co_table(doc)
    doc.add_paragraph("COURSE CONTENT:")
    for i, (title, topics) in enumerate(MODULES, 1):
        doc.add_paragraph(f"Module {i}: {title} (10 Hours)")
        for t, s in topics:
            doc.add_paragraph(topic_line(t, s), style="List Bullet")
    doc.add_paragraph("TEXT BOOKS:")
    doc.add_paragraph("T1: Cormen, T. H. Introduction to Algorithms. MIT Press, 2009.")
    doc.add_paragraph("ASSESSMENT SCHEDULE")
    t = doc.add_table(rows=3, cols=3)
    for r, row in zip(t.rows, [("Assessment", "Marks", "Weightage"), ("Mid-Term Examination", "50", "25%"), ("Continuous Assessment I", "20", "10%")]):
        for c, v in zip(r.cells, row):
            c.text = v
    doc.save(D / "syn_paragraph_modules.docx")
    golden("syn_paragraph_modules.docx", DETAILS, forbidden=["Mid-Term", "Continuous Assessment", "Cormen", "Hours"])


def make_unit_roman():
    doc = Document()
    doc.add_paragraph("Example Institute of Technology")
    info_table(doc)
    doc.add_paragraph("SYLLABUS")
    romans = ["I", "II", "III", "IV"]
    for r, (title, topics) in zip(romans, MODULES):
        doc.add_paragraph(f"UNIT {r} {title.upper() if r == 'II' else title}")
        doc.add_paragraph("; ".join(topic_line(t, s) for t, s in topics))
    # COs placed after the content
    co_table(doc)
    doc.add_paragraph("REFERENCES:")
    doc.add_paragraph("1. Weiss, M. A. Data Structures and Algorithm Analysis. Pearson, 2014.")
    doc.save(D / "syn_unit_roman.docx")
    mods = [(t.upper() if i == 1 else t, tp) for i, (t, tp) in enumerate(MODULES)]
    golden("syn_unit_roman.docx", DETAILS, modules=mods, forbidden=["Weiss", "Pearson"])


def make_dates_refs():
    doc = Document()
    doc.add_paragraph("Example University")
    info_table(doc)
    co_table(doc)
    doc.add_paragraph("COURSE CONTENT:")
    t = doc.add_table(rows=1 + len(MODULES), cols=3)
    t.rows[0].cells[0].text, t.rows[0].cells[1].text, t.rows[0].cells[2].text = "Module No", "Module Name", "Hours"
    for i, (r, (title, topics)) in enumerate(zip(t.rows[1:], MODULES), 1):
        r.cells[0].text = str(i)
        r.cells[1].text = title + ":"
        for tt, s in topics:
            r.cells[1].add_paragraph(topic_line(tt, s))
        r.cells[2].text = "10"
    doc.add_paragraph("REFERENCE MATERIALS:")
    for ref in ["R1: Sedgewick, R. Algorithms. Addison-Wesley, 2011.", "R2: Knuth, D. The Art of Computer Programming. Addison-Wesley."]:
        doc.add_paragraph(ref)
    doc.add_paragraph("TABLE 3: LESSON PLAN")
    lp = doc.add_table(rows=8, cols=4)
    rows = [("Session", "Date", "Topic", "CO"), ("1", "05-08-2026", "Module 1: Arrays and lists", "CO1"),
            ("2", "06-08-2026", "Continuous Assessment I", "CO1"), ("3", "12-08-2026", "Module 2: Sorting", "CO2"),
            ("4", "19-08-2026", "Mid-Term Examination", "CO1, CO2"), ("5", "26-08-2026", "Module 3: Recurrences", "CO3"),
            ("6", "02-09-2026", "Module 4: Graphs", "CO4"), ("7", "09-09-2026", "End-Term Examination", "CO1-CO4")]
    for r, row in zip(lp.rows, rows):
        for c, v in zip(r.cells, row):
            c.text = v
    doc.save(D / "syn_dates_refs.docx")
    golden("syn_dates_refs.docx", DETAILS, forbidden=["05-08-2026", "Continuous Assessment", "Mid-Term", "End-Term", "Sedgewick", "Knuth"])


def make_merged_cells():
    doc = Document()
    doc.add_paragraph("Example University")
    t = doc.add_table(rows=5, cols=2)
    t.rows[0].cells[0].merge(t.rows[0].cells[1])
    t.rows[0].cells[0].text = "COURSE INFORMATION"
    rows = [("Course Code", "CS2101"), ("Course Title", "Data Structures and Algorithms"), ("L-T-P-C", "3-1-0-4"), ("Semester", "III")]
    for r, (k, v) in zip(t.rows[1:], rows):
        r.cells[0].text, r.cells[1].text = k, v
    co_table(doc)
    doc.add_paragraph("DETAILED SYLLABUS")
    ct = doc.add_table(rows=2 + len(MODULES), cols=3)
    ct.rows[0].cells[0].merge(ct.rows[0].cells[2])
    ct.rows[0].cells[0].text = "TABLE 2: COURSE CONTENT"
    ct.rows[1].cells[0].text, ct.rows[1].cells[1].text, ct.rows[1].cells[2].text = "Unit", "Title", "Contents"
    for i, (r, (title, topics)) in enumerate(zip(ct.rows[2:], MODULES), 1):
        r.cells[0].text = str(i)
        r.cells[1].text = title
        r.cells[2].text = " ; ".join(topic_line(tt, s) for tt, s in topics)
    doc.save(D / "syn_merged_cells.docx")
    det = dict(DETAILS)
    det.pop("course_in_charge")
    golden("syn_merged_cells.docx", det)


def plain_text():
    lines = ["EXAMPLE UNIVERSITY", "Department of Computer Science", "", "Course Code: CS2101",
             "Course Name: Data Structures and Algorithms", "Credits (L-T-P-C): 3-1-0-4", "Semester: III", "",
             "COURSE OUTCOMES:"]
    lines += [f"{c}: {d}" for c, d in COS]
    lines += ["", "COURSE CONTENT:"]
    for i, (title, topics) in enumerate(MODULES, 1):
        lines.append(f"Module {i}: {title}")
        lines.append("; ".join(topic_line(t, s) for t, s in topics))
    lines += ["", "TEXT BOOKS:", "1. Cormen, T. H. Introduction to Algorithms. MIT Press, 2009.", "",
              "ASSESSMENT:", "Mid-Term Examination 50 marks", "End-Term Examination 100 marks"]
    return "\n".join(lines)


def make_txt():
    (D / "syn_plain.txt").write_text(plain_text(), encoding="utf-8")
    det = {k: v for k, v in DETAILS.items() if k != "course_in_charge"}
    golden("syn_plain.txt", det, forbidden=["Mid-Term", "Cormen"])


def make_pdfs():
    import fitz
    text = plain_text()
    doc = fitz.open()
    page = doc.new_page()
    y = 50
    for line in text.split("\n"):
        page.insert_text((50, y), line, fontsize=9)
        y += 13
        if y > 800:
            page = doc.new_page()
            y = 50
    doc.save(D / "syn_text.pdf")
    det = {k: v for k, v in DETAILS.items() if k != "course_in_charge"}
    golden("syn_text.pdf", det, forbidden=["Mid-Term", "Cormen"])
    # scanned: render each page to an image and build an image-only PDF
    scan = fitz.open()
    for p in doc:
        pix = p.get_pixmap(dpi=150)
        sp = scan.new_page(width=p.rect.width, height=p.rect.height)
        sp.insert_image(sp.rect, pixmap=pix)
    scan.save(D / "syn_scanned.pdf")
    golden("syn_scanned.pdf", det, forbidden=["Mid-Term", "Cormen"], needs="tesseract")


if __name__ == "__main__":
    make_paragraph_modules()
    make_unit_roman()
    make_dates_refs()
    make_merged_cells()
    make_txt()
    make_pdfs()
    print("synthetic fixtures written")
