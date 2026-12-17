"""SMARTQP_DISABLE_OTP: one test per mode."""
from fastapi.testclient import TestClient

from app.main import app
from tests.helpers import ensure_admin, create_faculty, FACULTY_PASSWORD


def test_flag_off_requires_otp(monkeypatch):
    monkeypatch.delenv("SMARTQP_DISABLE_OTP", raising=False)
    c = TestClient(app)
    fid = create_faculty(c, ensure_admin(c))
    r = c.post("/api/auth/login-step1", json={"user_id_or_email": fid, "password": FACULTY_PASSWORD, "portal": "faculty"})
    assert r.status_code == 200
    assert r.json()["status"] == "requires_otp" and not r.json().get("access_token")


def test_flag_on_returns_jwt_and_sends_no_email(monkeypatch):
    c = TestClient(app)
    fid = create_faculty(c, ensure_admin(c))
    monkeypatch.setenv("SMARTQP_DISABLE_OTP", "true")
    from app.services import otp_service
    sent = []
    # Even if a gateway were configured, nothing may be sent
    monkeypatch.setattr(otp_service, "RESEND_API_KEY", "would-send", raising=False)
    monkeypatch.setattr(otp_service, "send_resend_email", lambda *a, **k: sent.append(a) or (True, "sent"))
    for portal in ("faculty",):
        r = c.post("/api/auth/login-step1", json={"user_id_or_email": fid, "password": FACULTY_PASSWORD, "portal": portal})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["status"] == "success" and body["access_token"] and body["user"]["user_id"] == fid
        me = c.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
        assert me.status_code == 200
    admin = c.post("/api/auth/login-step1", json={"user_id_or_email": "admin01", "password": "AdminPass#2026", "portal": "admin"})
    assert admin.status_code == 200 and admin.json()["access_token"]
    ok, msg = otp_service.send_email_otp("someone@example.edu", "123456", "X")
    assert ok and "skipped" in msg
    assert sent == []
