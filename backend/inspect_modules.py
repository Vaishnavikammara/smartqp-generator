from pathlib import Path
import sys
sys.path.insert(0, str(Path(r"c:\Users\vaishu\Desktop\project\backend")))

from app.services.doc_parser import extract_text_from_file, parse_course_plan_metadata

files = [
    r"C:\Users\vaishu\.gemini\antigravity\brain\fdbd77f9-86f1-4b5e-afed-0bba8ff82991\.user_uploaded\media_1792863203023_a65e84f0.pdf",
    r"C:\Users\vaishu\.gemini\antigravity\brain\fdbd77f9-86f1-4b5e-afed-0bba8ff82991\.user_uploaded\media_1793023055441_066a075e.pdf",
    r"C:\Users\vaishu\.gemini\antigravity\brain\fdbd77f9-86f1-4b5e-afed-0bba8ff82991\.user_uploaded\media_1793340298556_5248d29e.docx"
]

for fp in files:
    p = Path(fp)
    if not p.exists(): continue
    text, used_ocr = extract_text_from_file(str(p), p.name)
    plan = parse_course_plan_metadata(text, p.name)
    print(f"=== File: {p.name} ===")
    print("Course:", plan.get("course_name"))
    for m in plan.get("modules", []):
        print(f"  Module {m.get('module_number')}:")
        print(f"    Topic: {m.get('module_name')}")
        sub_list = m.get('sub_topics') or m.get('subtopics') or []
        print(f"    Subtopics count: {len(sub_list)}")
        print(f"    Subtopics: {sub_list[:4]}")
        print(f"    Raw topics string: {m.get('topics')[:120]}...")
