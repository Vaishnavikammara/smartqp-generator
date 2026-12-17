"""Question templates follow the faculty's Bloom verb table, read well, and are varied."""
from collections import Counter
from types import SimpleNamespace
import json

from app.services.questions import bloom, templates as T
from app.services.questions.engine import QuestionEngine, _clean_topic_phrase

CTX = {"t": "prompt engineering", "s1": "tools", "s2": "memory", "s3": "tasks", "o": "tool use", "m": "Agentic AI",
       "task": "booking a trip by calling flight, hotel and payment APIs", "d": "robotics", "d2": "finance"}


def test_every_template_uses_verbs_listed_for_its_level():
    for bank in (T.CONCEPT, T.APPLICATION):
        for tid, band, lvl, kind, diag, text, pts in bank:
            q = T.fill(text, CTX)
            assert bloom.verb_fits(q, lvl), (tid, q, bloom.command_verb_sets(q))
            assert bloom.classify(q, band, kind, intended=lvl)[0] == lvl, (tid, q)


def test_faculty_table_is_used_verbatim():
    t = bloom.FACULTY_TABLE                                  # page 5 of "Blooms Taxonomy - LoL HoL"
    assert "identify" in t["L1"] and "identify" in t["L4"] and "illustrate" in t["L3"] and "paraphrase" in t["L2"]
    assert bloom.levels_of("identify") == ["L1", "L4"] and bloom.levels_of("illustrate") == ["L3"]
    assert bloom.levels_of("construct") == ["L6"]            # Create: never used in papers (cap L4)
    assert not bloom.single_keyword("Discuss the role of memory.")  # 'discuss' is not in the faculty's table


def test_topic_names_are_cleaned():
    assert _clean_topic_phrase("Concept of Agentic AI & Multi-step LLM workflows") == "Agentic AI and Multi-step LLM workflows"
    assert _clean_topic_phrase("Setting up environments (Windows/Mac, Git, Cursor IDE, APIs)") == "Setting up environments"
    assert _clean_topic_phrase("Multi-agent") == "Multi-agent systems"


def _agentic_engine():
    tree = lambda items: json.dumps([{"topic": t, "subtopics": s} for t, s in items])
    mods = [
        SimpleNamespace(id=1, module_number=1, module_name="Introduction to Agentic AI", co_mapping="CO1", extracted_text="", topics="",
                        topic_tree_json=tree([("Concept of Agentic AI & Multi-step LLM workflows", []), ("Prompt engineering for tool-based autonomy", []),
                                              ("Agent vs workflow patterns", []), ("Async Python and LLM function calling", []),
                                              ("Tool use and function execution in LLMs", [])])),
        SimpleNamespace(id=2, module_number=2, module_name="Multi-Agent Workflows", co_mapping="CO2", extracted_text="", topics="",
                        topic_tree_json=tree([("Designing with CrewAI", ["Agents", "tasks", "tools", "memory"]),
                                              ("Case Studies", ["Robotics", "Finance", "Smart Cities and Energy Grids"]),
                                              ("Pydantic AI", ["Introduction", "Creating Simple Agent", "dynamic memory"])])),
        SimpleNamespace(id=3, module_number=3, module_name="AutoGen and MCP", co_mapping="CO3", extracted_text="", topics="",
                        topic_tree_json=tree([("AutoGen", ["agents", "messaging", "single agent"]),
                                              ("multiple agent. MCP", ["Introduction", "Architecture", "context fragmentation", "clients"])])),
    ]
    subj = SimpleNamespace(id=99, subject_name="Agentic AI", course_name="Agentic AI", co_definitions=json.dumps([
        {"code": "CO1", "description": "Explain the core concepts of Agentic AI"},
        {"code": "CO2", "description": "Use OpenAI APIs to build simple agentic systems"},
        {"code": "CO3", "description": "Analyze agent messaging protocols"}]))
    return QuestionEngine(subj, mods), mods


def test_short_questions_are_varied_and_follow_counts():
    eng, mods = _agentic_engine()
    pool, out = [], []
    quotas = ["L1", "L1", "L1", "L2", "L2", "L2", "L3", "L4", "L1", "L2"]
    for i, q_lvl in enumerate(quotas):
        q = eng.generate_one(mods[i % 3], 2, "short answer", "Easy", None, None, "Set A", slot_key=f"a{i}", pool=pool, bloom_quota=q_lvl)
        pool.append({"question_text": q["question_text"]})
        out.append(q)
    assert [q["bloom_code"] for q in out] == quotas
    openings = Counter(" ".join(q["question_text"].split()[:2]).lower() for q in out)
    assert max(openings.values()) <= 2, openings      # no single stem dominates
    assert not any("what problem does" in q["question_text"].lower() for q in out)
    assert all(bloom.verb_fits(q["question_text"], q["bloom_code"]) for q in out)
    # extraction artefact repaired: "multiple agent. MCP" becomes topic "MCP"
    assert any(t.topic == "MCP" for t in eng.topics[3])
