import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file from project root or backend folder
env_path = Path(__file__).resolve().parent.parent / ".env"
if env_path.exists():
    load_dotenv(dotenv_path=env_path)
else:
    load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent

# Security & Auth
SECRET_KEY = os.getenv("SECRET_KEY", "smartqp-faculty-secure-jwt-key-change-in-prod-2026")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "10080"))  # 7 days session for seamless workflow

# Database Configuration (PostgreSQL supported, SQLite default for zero-friction setup)
_raw_db_url = os.getenv("DATABASE_URL")
if not _raw_db_url or _raw_db_url.strip() == "":
    if (PROJECT_ROOT / "smartqp.db").exists():
        DATABASE_URL = f"sqlite:///{(PROJECT_ROOT / 'smartqp.db').resolve().as_posix()}"
    else:
        DATABASE_URL = f"sqlite:///{(BASE_DIR / 'smartqp.db').resolve().as_posix()}"
elif _raw_db_url.startswith("sqlite:///./"):
    rel_db_name = _raw_db_url.replace("sqlite:///./", "")
    if (PROJECT_ROOT / rel_db_name).exists():
        DATABASE_URL = f"sqlite:///{(PROJECT_ROOT / rel_db_name).resolve().as_posix()}"
    else:
        DATABASE_URL = f"sqlite:///{(BASE_DIR / rel_db_name).resolve().as_posix()}"
else:
    DATABASE_URL = _raw_db_url

# AI / Gemini Configuration
# Configurable model ID verified against Google Gemini API catalog
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_MODEL = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# Multi-Set Uniqueness & Similarity
SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.85"))
MAX_RETRY_COUNT = int(os.getenv("MAX_RETRY_COUNT", "4"))

# Storage & Uploads
_upload_env = os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads"))
UPLOAD_DIR = Path(_upload_env) if Path(_upload_env).is_absolute() else (BASE_DIR / _upload_env)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

_export_env = os.getenv("EXPORT_DIR", str(BASE_DIR / "exports"))
EXPORT_DIR = Path(_export_env) if Path(_export_env).is_absolute() else (BASE_DIR / _export_env)
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

# Allowed file extensions for course plan uploads (including PPT/PPTX presentations)
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".pptx", ".ppt"}
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "25"))

# SMS Gateway Configuration (Fast2SMS / Twilio / Custom HTTP Gateway)
FAST2SMS_API_KEY = os.getenv("FAST2SMS_API_KEY", "")
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER", "")
SMS_GATEWAY_URL = os.getenv("SMS_GATEWAY_URL", "")

# Email / SMTP Configuration for Email OTP Verification
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM_NAME = os.getenv("SMTP_FROM_NAME", "SmartQP Portal")
SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() in ("true", "1", "yes")

# Free Transactional Email API Services (Resend & Brevo)
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
RESEND_FROM = os.getenv("RESEND_FROM", "SmartQP Examination Portal <onboarding@resend.dev>")
BREVO_API_KEY = os.getenv("BREVO_API_KEY", "")
BREVO_SENDER_EMAIL = os.getenv("BREVO_SENDER_EMAIL", "")
BREVO_SENDER_NAME = os.getenv("BREVO_SENDER_NAME", "SmartQP Examination Portal")




def otp_disabled() -> bool:
    """Demo switch: SMARTQP_DISABLE_OTP=true skips OTP at login and never sends email. Default false."""
    return (os.getenv("SMARTQP_DISABLE_OTP") or "false").strip().lower() in ("1", "true", "yes", "on")
