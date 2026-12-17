import sqlite3
from pathlib import Path

db_paths = [
    Path("c:/Users/vaishu/Desktop/project/smartqp.db"),
    Path("c:/Users/vaishu/Desktop/project/backend/smartqp.db")
]

for db_path in db_paths:
    if not db_path.exists():
        continue
    print(f"Migrating: {db_path}")
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # 1. Update users table
    cur.execute("PRAGMA table_info(users)")
    user_cols = [r[1] for r in cur.fetchall()]
    if "user_id" not in user_cols:
        cur.execute("ALTER TABLE users ADD COLUMN user_id VARCHAR(100)")
    if "role" not in user_cols:
        cur.execute("ALTER TABLE users ADD COLUMN role VARCHAR(50) DEFAULT 'faculty'")
    if "mobile_number" not in user_cols:
        cur.execute("ALTER TABLE users ADD COLUMN mobile_number VARCHAR(50)")
    if "is_active" not in user_cols:
        cur.execute("ALTER TABLE users ADD COLUMN is_active BOOLEAN DEFAULT 1")
    if "is_first_login" not in user_cols:
        cur.execute("ALTER TABLE users ADD COLUMN is_first_login BOOLEAN DEFAULT 0")

    # Update existing users to have default user_id and mobile if missing
    cur.execute("SELECT id, email, full_name, user_id, mobile_number FROM users")
    users = cur.fetchall()
    for uid, email, name, cur_uid, cur_mob in users:
        new_uid = cur_uid or f"FAC{uid:03d}"
        new_mob = cur_mob or f"+91987654321{uid}"
        cur.execute("UPDATE users SET user_id = ?, mobile_number = ?, role = 'faculty', is_active = 1 WHERE id = ?", (new_uid, new_mob, uid))

    # 2. Update subject_course_plans table
    cur.execute("PRAGMA table_info(subject_course_plans)")
    subj_cols = [r[1] for r in cur.fetchall()]
    if "school_name" not in subj_cols:
        cur.execute("ALTER TABLE subject_course_plans ADD COLUMN school_name VARCHAR(255)")
    if "program_name" not in subj_cols:
        cur.execute("ALTER TABLE subject_course_plans ADD COLUMN program_name VARCHAR(255)")
    if "lecture_hours" not in subj_cols:
        cur.execute("ALTER TABLE subject_course_plans ADD COLUMN lecture_hours INTEGER DEFAULT 3")
    if "tutorial_hours" not in subj_cols:
        cur.execute("ALTER TABLE subject_course_plans ADD COLUMN tutorial_hours INTEGER DEFAULT 0")
    if "practical_hours" not in subj_cols:
        cur.execute("ALTER TABLE subject_course_plans ADD COLUMN practical_hours INTEGER DEFAULT 0")
    if "credits" not in subj_cols:
        cur.execute("ALTER TABLE subject_course_plans ADD COLUMN credits INTEGER DEFAULT 3")
    if "weightage" not in subj_cols:
        cur.execute("ALTER TABLE subject_course_plans ADD COLUMN weightage VARCHAR(50) DEFAULT '100%'")
    if "raw_extracted_json" not in subj_cols:
        cur.execute("ALTER TABLE subject_course_plans ADD COLUMN raw_extracted_json TEXT")

    # 3. Update modules table
    cur.execute("PRAGMA table_info(modules)")
    mod_cols = [r[1] for r in cur.fetchall()]
    if "topics" not in mod_cols:
        cur.execute("ALTER TABLE modules ADD COLUMN topics TEXT")
    if "additional_materials" not in mod_cols:
        cur.execute("ALTER TABLE modules ADD COLUMN additional_materials TEXT")

    # 4. Update question_papers table
    cur.execute("PRAGMA table_info(question_papers)")
    qp_cols = [r[1] for r in cur.fetchall()]
    if "faculty_name" not in qp_cols:
        cur.execute("ALTER TABLE question_papers ADD COLUMN faculty_name VARCHAR(255)")
    if "school_name" not in qp_cols:
        cur.execute("ALTER TABLE question_papers ADD COLUMN school_name VARCHAR(255)")
    if "program_name" not in qp_cols:
        cur.execute("ALTER TABLE question_papers ADD COLUMN program_name VARCHAR(255)")
    if "examination_type" not in qp_cols:
        cur.execute("ALTER TABLE question_papers ADD COLUMN examination_type VARCHAR(100) DEFAULT 'End-Semester Examination'")
    if "lecture_hours" not in qp_cols:
        cur.execute("ALTER TABLE question_papers ADD COLUMN lecture_hours INTEGER DEFAULT 3")
    if "tutorial_hours" not in qp_cols:
        cur.execute("ALTER TABLE question_papers ADD COLUMN tutorial_hours INTEGER DEFAULT 0")
    if "practical_hours" not in qp_cols:
        cur.execute("ALTER TABLE question_papers ADD COLUMN practical_hours INTEGER DEFAULT 0")
    if "credits" not in qp_cols:
        cur.execute("ALTER TABLE question_papers ADD COLUMN credits INTEGER DEFAULT 3")
    if "weightage" not in qp_cols:
        cur.execute("ALTER TABLE question_papers ADD COLUMN weightage VARCHAR(50) DEFAULT '100%'")

    # Populate faculty_name in question_papers from users table if not set
    cur.execute("SELECT qp.id, u.full_name FROM question_papers qp LEFT JOIN users u ON qp.user_id = u.id")
    for qpid, fname in cur.fetchall():
        if fname:
            cur.execute("UPDATE question_papers SET faculty_name = ? WHERE id = ? AND (faculty_name IS NULL OR faculty_name = '')", (fname, qpid))

    # 5. Create otp_verifications table if not exists
    cur.execute("""
    CREATE TABLE IF NOT EXISTS otp_verifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        mobile_number VARCHAR(50) NOT NULL,
        otp_code VARCHAR(10) NOT NULL,
        purpose VARCHAR(50) DEFAULT 'login',
        expires_at DATETIME NOT NULL,
        attempts INTEGER DEFAULT 0,
        is_used BOOLEAN DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)

    conn.commit()
    conn.close()
    print(f"Migration completed successfully for: {db_path}")

print("All database migrations completed successfully!")
