"""
Test isolation: offline LLM, scratch database, and no real email or SMS.

Environment variables are set before the app is imported. load_dotenv() does not
override variables that already exist, so backend/.env keys are never used here.
"""
import os
import tempfile
from pathlib import Path

_DB = Path(os.environ.get("SMARTQP_TEST_DB") or (Path(tempfile.gettempdir()) / "smartqp_pytest.db"))
if not os.environ.get("SMARTQP_TEST_DB_KEEP") and _DB.exists():
    try:
        _DB.unlink()
    except OSError:
        pass
os.environ["DATABASE_URL"] = f"sqlite:///{_DB.as_posix()}"
os.environ["SMARTQP_LLM_MODE"] = "mock"
os.environ["SMARTQP_ENABLE_SHAP"] = "true"   # the SHAP tests exercise the feature; one test turns it off
for _k in ("GEMINI_API_KEY", "RESEND_API_KEY", "BREVO_API_KEY", "BREVO_SENDER_EMAIL", "SMTP_HOST", "SMTP_USER",
           "SMTP_PASSWORD", "FAST2SMS_API_KEY", "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "SMS_GATEWAY_URL"):
    os.environ[_k] = ""

import pytest  # noqa: E402

TEST_OTP = "246810"


@pytest.fixture(autouse=True)
def _no_outbound_mail(monkeypatch):
    """Belt and braces: any attempt to reach a mail or SMS gateway fails loudly in tests."""
    import smtplib
    from app.services import otp_service

    def _blocked(*a, **k):
        raise AssertionError("Tests must not send real email or SMS")

    monkeypatch.setattr(smtplib, "SMTP", _blocked)
    monkeypatch.setattr(smtplib, "SMTP_SSL", _blocked)
    # Deterministic OTP for tests (the code is otherwise only printed to the server console)
    monkeypatch.setattr(otp_service, "generate_otp", lambda length=6: TEST_OTP[:length])
    for name in ("send_resend_email", "send_brevo_email", "send_fast2sms", "send_twilio", "send_custom_gateway"):
        if hasattr(otp_service, name):
            monkeypatch.setattr(otp_service, name, _blocked)
    yield
