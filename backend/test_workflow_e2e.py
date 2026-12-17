import sys
import os
import json
from datetime import datetime

# Add backend to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.database import SessionLocal, engine
from app.models import (
    User, SubjectCoursePlan, QuestionPaper, PaperSet, Question,
    PaperRevision, PaperReview, PaperStatusHistory, OTPVerification
)
from app.auth import get_password_hash, create_access_token
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def run_tests():
    db = SessionLocal()
    print("=== STARTING SMARTQP WORKFLOW & OTP SECURITY VERIFICATION ===")

    try:
        # 1. Ensure test users exist
        admin = db.query(User).filter(User.role == "admin").first()
        if not admin:
            admin = User(
                user_id="ADM001",
                email="admin@university.edu",
                full_name="Dr. System Administrator",
                institute_name="Presidency University",
                department="Examination Cell",
                role="admin",
                roles="admin",
                is_primary_admin=True,
                hashed_password=get_password_hash("Password@123"),
                is_active=True,
                is_first_login=False
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)

        faculty = db.query(User).filter(User.user_id == "FAC_TEST").first()
        if not faculty:
            faculty = User(
                user_id="FAC_TEST",
                email="faculty_test@university.edu",
                full_name="Prof. Test Faculty",
                institute_name="Presidency University",
                department="Computer Science & Engineering",
                role="faculty",
                roles="faculty",
                hashed_password=get_password_hash("Password@123"),
                is_active=True,
                is_first_login=False
            )
            db.add(faculty)
            db.commit()
            db.refresh(faculty)

        moderator = db.query(User).filter(User.user_id == "MOD_TEST").first()
        if not moderator:
            moderator = User(
                user_id="MOD_TEST",
                email="moderator_test@university.edu",
                full_name="Dr. Assessment Moderator",
                institute_name="Presidency University",
                department="Computer Science & Engineering",
                role="moderator",
                roles="faculty,moderator",
                moderator_enabled=True,
                hashed_password=get_password_hash("Password@123"),
                is_active=True,
                is_first_login=False
            )
            db.add(moderator)
            db.commit()
            db.refresh(moderator)
        else:
            moderator.moderator_enabled = True
            moderator.roles = "faculty,moderator"
            db.commit()

        # Generate tokens
        admin_token = create_access_token({"sub": admin.email, "role": "admin", "roles": admin.roles})
        faculty_token = create_access_token({"sub": faculty.email, "role": "faculty", "roles": faculty.roles})
        moderator_token = create_access_token({"sub": moderator.email, "role": "moderator", "roles": moderator.roles})

        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        faculty_headers = {"Authorization": f"Bearer {faculty_token}"}
        moderator_headers = {"Authorization": f"Bearer {moderator_token}"}

        print("[OK] Test users & auth tokens generated successfully.")

        # 2. Test Admin Role Management
        print("\n--- Test 2: Admin User Roles Management ---")
        role_resp = client.post(
            f"/api/admin/users/{moderator.id}/roles",
            json={"roles": ["faculty", "moderator"]},
            headers=admin_headers
        )
        assert role_resp.status_code == 200, f"Role update failed: {role_resp.text}"
        print(f"[PASSED] Admin assigned roles: {role_resp.json()['roles']}")

        # 3. Create a test question paper for Faculty
        print("\n--- Test 3: Faculty Create & Submit Paper ---")
        paper = db.query(QuestionPaper).filter(QuestionPaper.title == "Test E2E Examination Paper").first()
        if paper:
            db.delete(paper)
            db.commit()

        subject = db.query(SubjectCoursePlan).filter(SubjectCoursePlan.user_id == faculty.id).first()
        if not subject:
            subject = SubjectCoursePlan(
                user_id=faculty.id,
                institute_name="Presidency University",
                department_name="Computer Science & Engineering",
                course_name="Machine Learning",
                subject_name="Machine Learning",
                subject_code="CSE301"
            )
            db.add(subject)
            db.commit()
            db.refresh(subject)

        paper = QuestionPaper(
            user_id=faculty.id,
            subject_id=subject.id,
            title="Test E2E Examination Paper",
            total_marks=100,
            num_sets=2,
            current_status="DRAFT",
            status="draft",
            faculty_name=faculty.full_name
        )
        db.add(paper)
        db.commit()
        db.refresh(paper)

        set_a = PaperSet(paper_id=paper.id, set_label="Set A", total_marks=100)
        db.add(set_a)
        db.commit()
        db.refresh(set_a)

        q1 = Question(
            set_id=set_a.id,
            question_number=1,
            marks=10,
            question_text="Explain Gradient Descent algorithm with suitable diagrams.",
            module_name="Optimization",
            question_type="Long Answer"
        )
        db.add(q1)
        db.commit()

        # Faculty submits paper
        sub_resp = client.post(
            f"/api/papers/{paper.id}/submit",
            json={"notes": "Please review for end semester examination."},
            headers=faculty_headers
        )
        assert sub_resp.status_code == 200, f"Paper submission failed: {sub_resp.text}"
        data = sub_resp.json()
        assert data["current_status"] == "SUBMITTED"
        print(f"[PASSED] Faculty submitted paper -> Status: {data['current_status']}")

        # Verify revision 1 created
        revs = db.query(PaperRevision).filter(PaperRevision.paper_id == paper.id).all()
        assert len(revs) >= 1, "PaperRevision v1 not created"
        print(f"[PASSED] Initial PaperRevision (v{revs[0].version_number}) recorded in DB.")

        # 4. Moderator Review & Request Changes
        print("\n--- Test 4: Moderator Review & Request Changes ---")
        start_resp = client.post(f"/api/moderator/papers/{paper.id}/start-review", headers=moderator_headers)
        assert start_resp.status_code == 200, f"Start review failed: {start_resp.text}"
        assert start_resp.json()["current_status"] == "UNDER_REVIEW"
        print("[PASSED] Moderator started review -> Status: UNDER_REVIEW")

        changes_resp = client.post(
            f"/api/moderator/papers/{paper.id}/request-changes",
            json={"comments": "Please add Bloom taxonomy levels and include one more numerical problem."},
            headers=moderator_headers
        )
        assert changes_resp.status_code == 200, f"Request changes failed: {changes_resp.text}"
        assert changes_resp.json()["current_status"] == "CHANGES_REQUESTED"
        print("[PASSED] Moderator requested changes -> Status: CHANGES_REQUESTED")

        # 5. Faculty Resubmission
        print("\n--- Test 5: Faculty Resubmission ---")
        resub_resp = client.post(
            f"/api/papers/{paper.id}/resubmit",
            json={"notes": "Updated Bloom levels and included numerical question."},
            headers=faculty_headers
        )
        assert resub_resp.status_code == 200, f"Resubmission failed: {resub_resp.text}"
        assert resub_resp.json()["current_status"] == "RESUBMITTED"
        assert resub_resp.json()["version_number"] >= 2
        print(f"[PASSED] Faculty resubmitted paper -> Status: RESUBMITTED (v{resub_resp.json()['version_number']})")

        # 6. Moderator Paper Approval with OTP
        print("\n--- Test 6: Moderator Paper Approval with Dedicated OTP ---")
        otp_req_resp = client.post(
            f"/api/moderator/papers/{paper.id}/request-approval-otp",
            headers=moderator_headers
        )
        assert otp_req_resp.status_code == 200, f"Request approval OTP failed: {otp_req_resp.text}"
        otp_data = otp_req_resp.json()
        dev_otp = otp_data.get("dev_otp")

        if not dev_otp:
            # Active mailer dispatched email to SMTP inbox; retrieve code from DB record for test
            otp_record = db.query(OTPVerification).filter(
                OTPVerification.user_id == moderator.id,
                OTPVerification.purpose == "PAPER_APPROVAL",
                OTPVerification.related_resource_id == str(paper.id),
                OTPVerification.is_used == False
            ).order_by(OTPVerification.created_at.desc()).first()
            assert otp_record is not None, "OTP record not found in database"
            dev_otp = otp_record.otp_code

        print(f"[PASSED] Approval OTP retrieved: {dev_otp}")

        # Verify approval with OTP
        approve_resp = client.post(
            f"/api/moderator/papers/{paper.id}/verify-approval-otp",
            json={"otp_code": dev_otp},
            headers=moderator_headers
        )
        assert approve_resp.status_code == 200, f"Verify approval OTP failed: {approve_resp.text}"
        assert approve_resp.json()["current_status"] == "APPROVED"
        print(f"[PASSED] Moderator paper approved with OTP -> Status: APPROVED (Approved by: {approve_resp.json()['approved_by']})")

        # 7. Admin Approved Papers View (Strict Filtering)
        print("\n--- Test 7: Admin Approved Papers Visibility ---")
        approved_resp = client.get("/api/admin/approved-papers", headers=admin_headers)
        assert approved_resp.status_code == 200
        approved_list = approved_resp.json()
        matching = [p for p in approved_list if p["id"] == paper.id]
        assert len(matching) == 1, "Approved paper not found in Admin approved-papers list"
        assert matching[0]["current_status"] == "APPROVED"
        print(f"[PASSED] Admin verified approved paper: '{matching[0]['title']}' signed off by {matching[0]['approved_by_name']}.")

        # 8. Test Disabled Moderator Access Security
        print("\n--- Test 8: Security Check: Disabled Moderator Account ---")
        # Admin disables moderator
        disable_resp = client.patch(
            f"/api/admin/users/{moderator.id}/moderator-access",
            json={"enabled": False},
            headers=admin_headers
        )
        assert disable_resp.status_code == 200
        print("[PASSED] Admin disabled moderator access.")

        # Moderator attempts API access -> must be rejected with 403 and exact message
        denied_api = client.get("/api/moderator/dashboard", headers=moderator_headers)
        assert denied_api.status_code == 403, f"Expected 403, got {denied_api.status_code}"
        expected_msg = "Moderator Access Disabled: Your Moderator account access has been disabled by the administrator. Please contact the administrator for further assistance."
        assert denied_api.json()["detail"] == expected_msg, f"Message mismatch: {denied_api.json()['detail']}"
        print("[PASSED] Disabled moderator API access rejected with HTTP 403 and exact security notice.")

        # Moderator attempts login step 1 -> must be rejected with 403 and exact message
        denied_login = client.post(
            "/api/auth/login-step1",
            json={
                "user_id_or_email": moderator.email,
                "password": "Password@123",
                "portal": "moderator"
            }
        )
        assert denied_login.status_code == 403, f"Expected 403, got {denied_login.status_code}"
        assert denied_login.json()["detail"] == expected_msg
        print("[PASSED] Disabled moderator login attempt blocked with HTTP 403 and exact security notice.")

        # Re-enable moderator access
        enable_resp = client.patch(
            f"/api/admin/users/{moderator.id}/moderator-access",
            json={"enabled": True},
            headers=admin_headers
        )
        assert enable_resp.status_code == 200
        print("[PASSED] Admin restored moderator access.")

        print("\n=============================================================")
        print("ALL WORKFLOW & OTP SECURITY VERIFICATIONS PASSED SUCCESSFULLY!")
        print("=============================================================")

    finally:
        db.close()

if __name__ == "__main__":
    run_tests()
