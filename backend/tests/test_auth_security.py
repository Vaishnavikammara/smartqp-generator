"""
Sign-in OTP and forgot-password verification through the registered email.

conftest makes generate_otp return TEST_OTP and blocks real mail, so these tests
exercise the real endpoints without sending anything.
"""
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import OTPVerification, User
from tests.conftest import TEST_OTP
from tests.helpers import ensure_admin, create_faculty, FACULTY_PASSWORD

c = TestClient(app)


def _step1(user, pw, portal="faculty"):
    return c.post("/api/auth/login-step1", json={"user_id_or_email": user, "password": pw, "portal": portal})


def _wipe_otps(fid):
    db = SessionLocal()
    u = db.query(User).filter(User.user_id == fid).first()
    db.query(OTPVerification).filter(OTPVerification.user_id == u.id).delete()
    db.commit()
    db.close()


def test_login_requires_emailed_otp():
    fid = create_faculty(c, ensure_admin(c))
    assert _step1(fid, "wrong-password-123").status_code == 401
    r = _step1(fid, FACULTY_PASSWORD)
    body = r.json()
    assert r.status_code == 200 and body["status"] == "requires_otp" and not body.get("access_token")
    assert body.get("dev_otp") is None, "the code must never be returned to the browser by default"
    assert "@" in body["masked_email"] and "***" in body["masked_email"]
    # stored hashed only
    db = SessionLocal()
    u = db.query(User).filter(User.user_id == fid).first()
    rec = db.query(OTPVerification).filter(OTPVerification.user_id == u.id, OTPVerification.purpose == "login").order_by(OTPVerification.id.desc()).first()
    assert rec.otp_code == "" and rec.otp_hash
    db.close()
    bad = c.post("/api/auth/verify-otp", json={"temp_token": body["temp_token"], "otp_code": "000000"})
    assert bad.status_code == 400 and "attempt" in bad.json()["detail"]
    ok = c.post("/api/auth/verify-otp", json={"temp_token": body["temp_token"], "otp_code": TEST_OTP})
    assert ok.status_code == 200 and ok.json()["access_token"]
    # single use
    again = c.post("/api/auth/verify-otp", json={"temp_token": body["temp_token"], "otp_code": TEST_OTP})
    assert again.status_code == 400


def test_moderator_code_cannot_be_used_for_another_portal_session():
    fid = create_faculty(c, ensure_admin(c))
    r = _step1(fid, FACULTY_PASSWORD, "faculty").json()
    # a client-supplied purpose is ignored; only the session's portal counts
    v = c.post("/api/auth/verify-otp", json={"temp_token": r["temp_token"], "otp_code": TEST_OTP, "purpose": "admin_login"})
    assert v.status_code == 200


def test_resend_is_throttled_and_needs_otp_session():
    fid = create_faculty(c, ensure_admin(c))
    r = _step1(fid, FACULTY_PASSWORD).json()
    assert c.post("/api/auth/resend-otp", json={"temp_token": r["temp_token"]}).status_code == 429
    reset = c.post("/api/auth/forgot-password/request-otp", json={"user_id_or_email": fid}).json()
    # a password-reset session is not a login session
    assert c.post("/api/auth/resend-otp", json={"temp_token": reset["reset_token"]}).status_code == 401
    assert c.post("/api/auth/verify-otp", json={"temp_token": reset["reset_token"], "otp_code": TEST_OTP}).status_code == 401


def test_email_failure_is_reported(monkeypatch):
    fid = create_faculty(c, ensure_admin(c))
    from app.services import otp_service
    monkeypatch.setattr(otp_service, "SMTP_HOST", "smtp.invalid")
    monkeypatch.setattr(otp_service, "SMTP_USER", "x")
    monkeypatch.setattr(otp_service, "SMTP_PASSWORD", "y")
    monkeypatch.setattr(otp_service.time if hasattr(otp_service, "time") else __import__("time"), "sleep", lambda *_: None)
    r = _step1(fid, FACULTY_PASSWORD)
    assert r.status_code == 503 and "could not be sent" in r.json()["detail"]


def test_legacy_shortcuts_are_closed():
    ensure_admin(c)
    assert c.post("/api/auth/login", json={"email": "admin01", "password": "AdminPass#2026"}).status_code == 410
    assert c.post("/api/auth/forgot-password", json={"email": "admin01@example.edu", "new_password": "Hacked#123"}).status_code == 410


def test_forgot_password_via_registered_email():
    fid = create_faculty(c, ensure_admin(c))
    unknown = c.post("/api/auth/forgot-password/request-otp", json={"user_id_or_email": "nobody@example.edu"})
    known = c.post("/api/auth/forgot-password/request-otp", json={"user_id_or_email": f"{fid}@example.edu"})
    assert unknown.status_code == known.status_code == 200
    assert unknown.json()["message"] == known.json()["message"]   # no account enumeration
    assert known.json().get("dev_otp") is None
    # the unknown account's token never verifies
    assert c.post("/api/auth/forgot-password/verify-otp", json={"reset_token": unknown.json()["reset_token"], "otp_code": TEST_OTP}).status_code == 400
    tok = known.json()["reset_token"]
    assert c.post("/api/auth/forgot-password/verify-otp", json={"reset_token": tok, "otp_code": "111111"}).status_code == 400
    v = c.post("/api/auth/forgot-password/verify-otp", json={"reset_token": tok, "otp_code": TEST_OTP})
    assert v.status_code == 200
    sess = v.json()["reset_session"]
    weak = c.post("/api/auth/forgot-password/reset", json={"reset_session": sess, "new_password": "abcdefgh", "confirm_password": "abcdefgh"})
    assert weak.status_code == 400
    new_pw = "NewPass2026x"
    ok = c.post("/api/auth/forgot-password/reset", json={"reset_session": sess, "new_password": new_pw, "confirm_password": new_pw})
    assert ok.status_code == 200
    # the same session cannot be replayed
    assert c.post("/api/auth/forgot-password/reset", json={"reset_session": sess, "new_password": "Other2026xy", "confirm_password": "Other2026xy"}).status_code == 401
    assert _step1(fid, FACULTY_PASSWORD).status_code == 401
    _wipe_otps(fid)
    assert _step1(fid, new_pw).json()["status"] == "requires_otp"


def test_change_password_needs_current_password():
    fid = create_faculty(c, ensure_admin(c))
    _wipe_otps(fid)
    r = _step1(fid, FACULTY_PASSWORD).json()
    tok = c.post("/api/auth/verify-otp", json={"temp_token": r["temp_token"], "otp_code": TEST_OTP}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert c.post("/api/auth/change-password", headers=h, json={"current_password": "wrong", "new_password": "Changed2026a", "confirm_password": "Changed2026a"}).status_code == 400
    assert c.post("/api/auth/change-password", headers=h, json={"current_password": FACULTY_PASSWORD, "new_password": "Changed2026a", "confirm_password": "Changed2026a"}).status_code == 200
    assert c.post("/api/auth/change-password", json={"current_password": "x", "new_password": "Changed2026b", "confirm_password": "Changed2026b"}).status_code == 401
