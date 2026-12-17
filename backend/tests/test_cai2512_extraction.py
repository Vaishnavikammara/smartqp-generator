"""Regression: CAI2512 Essentials of AI (Presidency PDF). Module titles are printed in bold on the first line of
the "Module Name" cell, with the topics below them; topic lists use "- " and "." as separators."""
from pathlib import Path

from app.services.extraction.adapter import parse_course_plan_document

PDF = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "course_plans" / "CAI2512_Essentials_of_AI.pdf"


def _plan():
    return parse_course_plan_document(str(PDF), PDF.name)


def test_header_and_cos():
    p = _plan()
    assert p["course_name"] == "Essentials of AI" and p["credit_structure"] == "3-0-0-3"
    assert [c["code"] for c in p["course_outcomes"]] == ["CO1", "CO2", "CO3", "CO4", "CO5"]
    assert [c["bloom_level"] for c in p["course_outcomes"]] == ["Understand", "Apply", "Apply", "Understand", "Analyze"]


def test_module_titles_hours_and_topics():
    mods = _plan()["modules"]
    assert [m["module_name"] for m in mods] == [
        "Introduction to Artificial Intelligence", "Problem Solving & Path Searching", "Data Collection and Pre-Processing",
        "Social, Ethical, and Economic Impacts of AI", "Advanced AI Technologies case study"]
    assert [str(m["hours"]) for m in mods] == ["9", "10", "8", "9", "9"]
    topics = {m["module_number"]: [t["topic"] for t in m["topic_tree"]] for m in mods}
    assert topics[2] == ["Finding Answers", "Blind Searching", "Smart Searching"]
    blind = next(t for t in mods[1]["topic_tree"] if t["topic"] == "Blind Searching")
    assert "Breadth-First Search (BFS)" in blind["subtopics"][0]            # a real hyphen is kept
    assert topics[3] == ["Foundations and the Role of Data in AI Systems", "Taxonomy of Engineering Data",
                         "Data Collection Methodologies and Acquisition Pipelines", "Data Preparation Foundations",
                         "Data Manipulation, Transformation, and Feature Scaling",
                         "Data Augmentation Techniques for Unstructured Data"]
    assert "Semi-Structured Data" in mods[2]["topic_tree"][1]["subtopics"]
    assert "AI and ML in Healthcare" in topics[5] and "Medical Imaging" in topics[5]
    assert all(len(m["module_name"]) < 60 for m in mods)                   # titles never carry the topic list
