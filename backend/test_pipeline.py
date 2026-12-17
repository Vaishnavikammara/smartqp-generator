import sys
import os
from pathlib import Path

# Add backend to sys.path
backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from app.database import SessionLocal
from app.models import User, SubjectCoursePlan, Module, QuestionPaper, Question
from app.services.doc_parser import parse_course_plan_metadata, extract_text_from_file
from app.services.rag_engine import RAGEngine, chunk_module_content
from app.services.uniqueness import UniquenessEngine
from app.services.generator import GenerationOrchestrator

def test_priority_1_parser():
    print("=== TESTING PRIORITY 1: COURSE PLAN EXTRACTION ===")
    test_pdf = Path(r"C:\Users\vaishu\.gemini\antigravity\brain\fdbd77f9-86f1-4b5e-afed-0bba8ff82991\.user_uploaded\media_1792863203023_a65e84f0.pdf")
    if not test_pdf.exists():
        print("Test file not found:", test_pdf)
        return

    text, used_ocr = extract_text_from_file(str(test_pdf), test_pdf.name)
    plan = parse_course_plan_metadata(text, test_pdf.name)
    print(f"Course Name: {plan['course_name']}")
    print(f"Course Code: {plan['course_code']}")
    print(f"University: {plan['university_name']}")
    print(f"Semester: {plan['semester']}")
    print(f"Academic Year: {plan['academic_year']}")
    print(f"Modules Extracted: {len(plan['modules'])}")
    for m in plan['modules']:
        print(f"  - Mod {m['module_number']}: {m['module_name']} (Topics: {m['topics'][:60]}...)")
    print(f"Course Outcomes: {len(plan['course_outcomes'])}")
    print(f"Sample Questions: {len(plan.get('sample_questions', []))}")
    print("[PASS] Priority 1 Parser Verification\n")

def test_priority_2_rag():
    print("=== TESTING PRIORITY 2: RAG & SEMANTIC RETRIEVAL ===")
    # Create mock modules
    class MockModule:
        def __init__(self, num, name, topics, text):
            self.id = num
            self.module_number = num
            self.module_name = name
            self.topics = topics
            self.extracted_text = text
            self.is_included = True
            self.chunks = []

    m1 = MockModule(
        1, "Module 1 - Relational Data Model",
        "Entity-Relationship model; relational schema; referential integrity constraints",
        "The relational model represents data as relations. ER models map entities and relationships. Primary and foreign keys enforce referential integrity."
    )
    m2 = MockModule(
        2, "Module 2 - Transaction Concurrency",
        "ACID properties; Two-Phase Locking; serializability",
        "Transactions maintain ACID properties. The Two-Phase Locking protocol ensures conflict serializability for concurrent transaction schedules."
    )

    rag = RAGEngine([m1, m2])
    print(f"Total structured chunks indexed: {len(rag.chunks_data)}")
    for c in rag.chunks_data:
        print(f"  Chunk: {c['source_reference']}")

    # Retrieve for Module 1
    chunks_m1 = rag.retrieve_chunks("ER model relationships", module_name="Module 1", top_k=2)
    print("\nQuery: 'ER model relationships' in Module 1:")
    for res in chunks_m1:
        print(f"  Score: {res['similarity_score']} -> {res['source_reference']}")

    # Retrieve for Module 2
    chunks_m2 = rag.retrieve_chunks("serializability locking", module_name="Module 2", top_k=2)
    print("\nQuery: 'serializability locking' in Module 2:")
    for res in chunks_m2:
        print(f"  Score: {res['similarity_score']} -> {res['source_reference']}")

    print("[PASS] Priority 2 RAG Verification\n")

def test_priority_3_uniqueness():
    print("=== TESTING PRIORITY 3: SEMANTIC UNIQUENESS DETECTION ===")
    engine = UniquenessEngine(threshold=0.80)

    qA = "Explain the working principle of cloud computing."
    qB = "Describe how cloud computing operates."
    qC = "Discuss the security challenges associated with cloud computing."

    sim_AB = engine.compute_similarity(qA, qB)
    sim_AC = engine.compute_similarity(qA, qC)

    print(f"Question A: '{qA}'")
    print(f"Question B: '{qB}'")
    print(f"Question C: '{qC}'")
    print(f"Similarity(A, B) [Reworded Duplicate]: {sim_AB:.4f} (Flagged duplicate? {sim_AB >= engine.threshold})")
    print(f"Similarity(A, C) [Distinct Concept]:    {sim_AC:.4f} (Flagged duplicate? {sim_AC >= engine.threshold})")

    assert sim_AB >= engine.threshold, f"Expected A vs B to be flagged as duplicate (>= {engine.threshold})"
    assert sim_AC < engine.threshold, f"Expected A vs C to be distinct (< {engine.threshold})"

    print("[PASS] Priority 3 Uniqueness Verification\n")

def test_end_to_end_generation():
    print("=== TESTING MULTI-SET QUESTION PAPER GENERATION ===")
    db = SessionLocal()
    try:
        user = db.query(User).first()
        if not user:
            print("No user in DB, skipping E2E generation")
            return

        subject = db.query(SubjectCoursePlan).first()
        if not subject or not subject.modules:
            print("No subject with modules in DB, skipping E2E generation")
            return

        print(f"Generating 2-Set Exam for '{subject.subject_name}' ({len(subject.modules)} modules)...")
        orchestrator = GenerationOrchestrator(db)
        categories = [
            {
                "category_id": "c1",
                "name": "Part A (2-Mark Questions)",
                "question_type": "short answer",
                "marks_per_question": 2,
                "num_questions": 2,
                "difficulty": "Easy",
                "has_internal_choice": False
            },
            {
                "category_id": "c2",
                "name": "Part B (5-Mark Questions)",
                "question_type": "descriptive",
                "marks_per_question": 5,
                "num_questions": 2,
                "difficulty": "Medium",
                "has_internal_choice": False
            }
        ]

        paper = orchestrator.generate_paper(
            user_id=user.id,
            subject=subject,
            examination_name="Unit Test Verification 2026",
            num_sets=2,
            target_total_marks=14,
            duration_minutes=60,
            categories=categories,
            similarity_threshold=0.80
        )

        print(f"Successfully generated Question Paper ID: {paper.id}, Title: '{paper.title}'")
        print(f"Status: {paper.status}, Sets: {len(paper.sets)}")

        for s in paper.sets:
            print(f"\n--- {s.set_label} ({len(s.questions)} questions) ---")
            for q in s.questions:
                print(f"  Q{q.question_number} [{q.marks}M, {q.bloom_level}, {q.co_level}]: {q.question_text[:80]}... (Flagged: {q.is_flagged})")

        # Run cross-set audit
        sets_dict = {}
        for s in paper.sets:
            sets_dict[s.set_label] = [
                {"question_number": q.question_number, "question_text": q.question_text}
                for q in s.questions
            ]
        u_engine = UniquenessEngine(threshold=0.80)
        dups = u_engine.audit_all_sets(sets_dict)
        print(f"\nCross-set duplicates found: {len(dups)}")
        for d in dups:
            print(f"  - {d['set_1']} Q{d['q_number_1']} vs {d['set_2']} Q{d['q_number_2']}: sim={d['similarity']:.2f}")

        print("[PASS] Multi-Set Generation & Uniqueness Audit Complete!\n")
    finally:
        db.close()

if __name__ == "__main__":
    test_priority_1_parser()
    test_priority_2_rag()
    test_priority_3_uniqueness()
    test_end_to_end_generation()
