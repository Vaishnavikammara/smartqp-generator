import sys, os, re
sys.path.insert(0, os.path.abspath('backend'))

from app.database import SessionLocal
from app.models import User, SubjectCoursePlan, Module

# Test topic cleaning & question generation on Deep Learning and DBMS
dl_text = """
Gen Adversial networks- Generatives, discriminator losses
Introduction to GANs
Architecture of GAN
Working Process of GAN
Generator Loss
Discriminator Loss
Adversarial Training
Types of GANs
Advantages and Limitations of GANs
Application of GANs
"""

dbms_text = """
Relational model concepts, relations, schemas, domain constraints, key constraints, referential integrity and foreign keys.
SQL DDL, DML, relational algebra select, project, join, aggregate functions and group by clauses.
"""

os_text = """
Deadlocks, conditions for deadlocks, deadlock prevention, avoidance, detection, and recovery.
Memory management, paging, segmentation, page replacement algorithms, virtual memory, thrashing.
"""

from test_universal_q import clean_and_categorize_topic, build_universal_question

print("=== VERIFYING UNIVERSAL QUESTION GENERATION ===")
cases = [
    ("Deep Learning", ["Introduction to GANs", "Architecture of GAN", "Generator Loss", "Adversarial Training", "Advantages and Limitations of GANs", "Application of GANs"]),
    ("Database Management Systems", ["relational model schemas", "domain constraints and key constraints", "referential integrity and foreign keys", "SQL DDL and DML commands", "relational algebra select, project, join"]),
    ("Operating Systems", ["deadlocks and starvation", "paging and segmentation", "page replacement algorithms", "virtual memory and thrashing"])
]

for subj, topics in cases:
    print(f"\n==================== {subj.upper()} ====================")
    for idx, t in enumerate(topics):
        q2 = build_universal_question(t, 2, "Easy", "Set A", subj, idx=idx)
        q5 = build_universal_question(t, 5, "Medium", "Set A", subj, idx=idx)
        q10 = build_universal_question(t, 10, "Hard", "Set A", subj, idx=idx)
        if q2:
            print(f"\n[{t}] -> ({q2['concept']}) [{q2['focus']}]")
            print(f"  2M:  {q2['question']} [{q2['bloom']}]")
            print(f"  5M:  {q5['question']} [{q5['bloom']}]")
            print(f"  10M: {q10['question']} [{q10['bloom']}]")
