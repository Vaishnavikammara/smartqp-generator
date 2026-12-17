"""Shared helpers for API tests using the real login flow with the OTP test path.

With no mail gateway configured (as in tests), the OTP endpoints return the code as
`dev_otp`. That is the project's existing development bypass; no email is sent.
"""
import uuid

ADMIN_PASSWORD = "AdminPass#2026"
FACULTY_PASSWORD = "FacultyPass#2026"


def ensure_admin(client):
    """Returns an admin bearer token, creating the primary admin on a fresh database."""
    status = client.get("/api/auth/admin/status").json()
    if not status.get("has_admin"):
        res = client.post("/api/auth/admin/setup-initial", json={
            "user_id": "admin01", "full_name": "Test Administrator", "email": "admin01@example.edu",
            "mobile_number": "9000000001", "institute_name": "Example University",
            "department": "Academic Administration", "password": ADMIN_PASSWORD,
        })
        assert res.status_code == 200, res.text
        return res.json()["access_token"]
    return login(client, "admin01", ADMIN_PASSWORD, portal="admin")


def login(client, user, password, portal="faculty"):
    res = client.post("/api/auth/login-step1", json={"user_id_or_email": user, "password": password, "portal": portal})
    assert res.status_code == 200, res.text
    data = res.json()
    if data.get("access_token") and data.get("status") == "success":
        return data["access_token"]
    if data.get("status") == "requires_first_login_password_change":
        r2 = client.post("/api/auth/first-login-change-password", json={
            "temp_token": data["temp_token"], "new_password": password, "confirm_password": password})
        assert r2.status_code == 200, r2.text
        return r2.json()["access_token"]
    from tests.conftest import TEST_OTP
    otp = data.get("dev_otp") or TEST_OTP
    r3 = client.post("/api/auth/verify-otp", json={"temp_token": data["temp_token"], "otp_code": otp,
                                                   "purpose": data.get("purpose", "login")})
    assert r3.status_code == 200, r3.text
    return r3.json()["access_token"]


def create_faculty(client, admin_token, faculty_id=None):
    fid = faculty_id or f"fac{uuid.uuid4().hex[:6]}"
    res = client.post("/api/admin/faculty", headers={"Authorization": f"Bearer {admin_token}"}, json={
        "faculty_name": f"Dr. Test {fid}", "faculty_id": fid, "email": f"{fid}@example.edu",
        "mobile_number": "9000000002", "department": "Computer Science", "initial_password": FACULTY_PASSWORD,
    })
    assert res.status_code == 200, res.text
    return fid


def faculty_token(client, faculty_id=None):
    admin = ensure_admin(client)
    fid = create_faculty(client, admin, faculty_id)
    return login(client, fid, FACULTY_PASSWORD), fid
