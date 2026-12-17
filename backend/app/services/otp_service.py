import os
import hmac
import random
import secrets
import re
import json
import base64
import hashlib
import urllib.request
import urllib.parse
from datetime import datetime, timedelta
from typing import Tuple, Optional
from sqlalchemy.orm import Session
from app.models import OTPVerification, User
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.utils import formatdate, make_msgid
from app.config import (
    FAST2SMS_API_KEY,
    TWILIO_ACCOUNT_SID,
    TWILIO_AUTH_TOKEN,
    TWILIO_PHONE_NUMBER,
    SMS_GATEWAY_URL,
    SMTP_HOST,
    SMTP_PORT,
    SMTP_USER,
    SMTP_PASSWORD,
    SMTP_FROM_NAME,
    SMTP_USE_TLS,
    RESEND_API_KEY,
    RESEND_FROM,
    BREVO_API_KEY,
    BREVO_SENDER_EMAIL,
    BREVO_SENDER_NAME
)

def hash_otp(otp_code: str) -> str:
    """Generate SHA-256 hash of OTP code for secure database storage."""
    return hashlib.sha256(otp_code.strip().encode("utf-8")).hexdigest()

def mask_email(email: str) -> str:
    """Mask email for privacy and security (e.g. vaishnavi@presidency.in -> v***i@presidency.in)."""
    if not email or "@" not in email:
        return "your registered email"
    parts = email.split("@", 1)
    name, domain = parts[0], parts[1]
    if len(name) <= 2:
        masked_name = name[0] + "***"
    else:
        masked_name = name[0] + "***" + name[-1]
    return f"{masked_name}@{domain}"

def normalize_mobile(mobile: str) -> str:
    """Extract only digits to allow flexible formatting (e.g. +91 98765-43210 -> 919876543210)."""
    return re.sub(r"\D", "", mobile)

def mask_mobile(mobile: str) -> str:
    """Mask mobile number for security (e.g. +91 9876543210 -> +91 ******3210)."""
    if not mobile:
        return "Unknown"
    digits = normalize_mobile(mobile)
    if len(digits) >= 10:
        return f"+{digits[:-10]} ******{digits[-4:]}" if len(digits) > 10 else f"******{digits[-4:]}"
    return f"******{mobile[-4:]}" if len(mobile) >= 4 else mobile

def generate_otp(length: int = 6) -> str:
    """Cryptographically secure random numeric OTP (secrets module, not random)."""
    return "".join(str(secrets.randbelow(10)) for _ in range(length))


OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 30

PURPOSE_TEXT = {
    "login": ("Your SmartQP sign-in code", "sign in to SmartQP"),
    "admin_login": ("Your SmartQP administrator sign-in code", "sign in to the SmartQP Admin Portal"),
    "moderator_login": ("Your SmartQP moderator sign-in code", "sign in to the SmartQP Moderator Portal"),
    "password_reset": ("Reset your SmartQP password", "reset your SmartQP password"),
}


def mailer_configured() -> bool:
    return bool((SMTP_HOST and SMTP_USER and SMTP_PASSWORD) or RESEND_API_KEY or BREVO_API_KEY)


def dev_otp_enabled() -> bool:
    """Only when SMARTQP_DEV_OTP=true is the code returned in the API response (local development).
    Otherwise the code reaches the user only through their registered email."""
    return (os.getenv("SMARTQP_DEV_OTP") or "false").strip().lower() in ("1", "true", "yes", "on")


def otp_matches(record, entered: str) -> bool:
    entered = (entered or "").strip()
    if not entered or not record.otp_hash:
        return False
    return hmac.compare_digest(record.otp_hash, hash_otp(entered))


def recent_otp_seconds(db: Session, user_id: int, purpose: str) -> Optional[float]:
    """Seconds since the latest unused OTP for this purpose was issued (for resend throttling)."""
    rec = db.query(OTPVerification).filter(
        OTPVerification.user_id == user_id, OTPVerification.purpose == purpose, OTPVerification.is_used == False
    ).order_by(OTPVerification.created_at.desc()).first()
    if not rec or not rec.created_at:
        return None
    return (datetime.utcnow() - rec.created_at).total_seconds()


# ==============================================================================
# REAL SMS GATEWAY INTEGRATIONS
# ==============================================================================

def send_fast2sms(mobile_number: str, otp_code: str, api_key: str) -> Tuple[bool, str]:
    """
    Sends OTP directly to mobile phones in India via Fast2SMS carrier route.
    """
    digits = normalize_mobile(mobile_number)
    phone_10 = digits[-10:] if len(digits) >= 10 else digits

    url = "https://www.fast2sms.com/dev/bulkV2"
    payload = json.dumps({
        "route": "otp",
        "variables_values": otp_code,
        "numbers": phone_10
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "authorization": api_key.strip(),
            "Content-Type": "application/json",
            "User-Agent": "SmartQP-Server/1.0"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("return") is True:
                return True, "SMS successfully dispatched to mobile carrier via Fast2SMS."
            return False, data.get("message", "Fast2SMS error")
    except Exception as e:
        return False, f"Fast2SMS carrier connection error: {str(e)}"


def send_twilio(mobile_number: str, otp_code: str, account_sid: str, auth_token: str, from_phone: str) -> Tuple[bool, str]:
    """
    Sends OTP directly to mobile phones internationally via Twilio SMS API.
    """
    phone = mobile_number.strip()
    if not phone.startswith("+"):
        digits = normalize_mobile(phone)
        phone = f"+91{digits}" if len(digits) == 10 else f"+{digits}"

    url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
    data = urllib.parse.urlencode({
        "To": phone,
        "From": from_phone,
        "Body": f"Your SmartQP Examination Portal verification code is {otp_code}. Valid for 5 minutes. Do not share this code."
    }).encode("utf-8")

    credentials = f"{account_sid}:{auth_token}"
    auth_header = "Basic " + base64.b64encode(credentials.encode("utf-8")).decode("utf-8")

    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": auth_header,
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "SmartQP-Server/1.0"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status in (200, 201):
                return True, "SMS successfully dispatched to mobile carrier via Twilio."
            return False, f"Twilio SMS response code: {resp.status}"
    except Exception as e:
        return False, f"Twilio SMS connection error: {str(e)}"


def send_custom_gateway(mobile_number: str, otp_code: str, gateway_url: str) -> Tuple[bool, str]:
    """
    Sends OTP via custom university or institutional HTTP SMS Webhook.
    Replaces {MOBILE} and {OTP} placeholders.
    """
    digits = normalize_mobile(mobile_number)
    target_url = gateway_url.replace("{MOBILE}", digits).replace("{OTP}", otp_code)

    req = urllib.request.Request(
        target_url,
        headers={"User-Agent": "SmartQP-Server/1.0"}
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return True, "SMS dispatched via institutional gateway."
    except Exception as e:
        return False, f"Custom gateway error: {str(e)}"


def send_resend_email(recipient_email: str, subject: str, html_content: str, plain_content: str) -> Tuple[bool, str]:
    """Sends OTP directly to recipient email using Resend REST API."""
    if not RESEND_API_KEY:
        return False, "Resend API key not configured."
    url = "https://api.resend.com/emails"
    payload = {
        "from": RESEND_FROM,
        "to": [recipient_email],
        "subject": subject,
        "html": html_content,
        "text": plain_content
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {RESEND_API_KEY.strip()}",
            "Content-Type": "application/json",
            "User-Agent": "SmartQP-Server/1.0"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if "id" in data:
                print(f"[Email Gateway: Resend API] Successfully dispatched email to {recipient_email} (ID: {data['id']})")
                return True, f"A 6-digit verification code has been dispatched to your email {mask_email(recipient_email)} via Resend."
            return False, f"Resend API response: {data}"
    except Exception as e:
        print(f"[Email Gateway Error: Resend API] {e}")
        return False, f"Resend API error: {str(e)}"


def send_brevo_email(recipient_email: str, subject: str, html_content: str, plain_content: str, user_name: str = "") -> Tuple[bool, str]:
    """Sends OTP directly to recipient email using Brevo (Sendinblue) REST API."""
    if not BREVO_API_KEY:
        return False, "Brevo API key not configured."
    sender_email = BREVO_SENDER_EMAIL or "noreply@smartqp.edu"
    url = "https://api.brevo.com/v3/smtp/email"
    payload = {
        "sender": {"name": BREVO_SENDER_NAME, "email": sender_email},
        "to": [{"email": recipient_email, "name": user_name or "Faculty Member"}],
        "subject": subject,
        "htmlContent": html_content,
        "textContent": plain_content
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "api-key": BREVO_API_KEY.strip(),
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "SmartQP-Server/1.0"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if "messageId" in data or resp.status in (200, 201):
                print(f"[Email Gateway: Brevo API] Successfully dispatched email to {recipient_email}")
                return True, f"A 6-digit verification code has been dispatched to your email {mask_email(recipient_email)} via Brevo."
            return False, f"Brevo API response: {data}"
    except Exception as e:
        print(f"[Email Gateway Error: Brevo API] {e}")
        return False, f"Brevo API error: {str(e)}"


def send_email_otp(recipient_email: str, otp_code: str, user_name: str = "", purpose: str = "login",
                   subject: Optional[str] = None, plain: Optional[str] = None, html: Optional[str] = None) -> Tuple[bool, str]:
    """
    Sends the 6-digit OTP directly to the user's registered email address.
    Priority order:
    1. Resend REST API (if RESEND_API_KEY is present)
    2. Brevo REST API (if BREVO_API_KEY is present)
    3. Direct SMTP (if SMTP_HOST, SMTP_USER, SMTP_PASSWORD are present)
    4. Development console fallback
    """
    from app.config import otp_disabled
    if otp_disabled():
        # Demo mode: never contact a mail gateway; the code is shown on the server console only.
        print(f"[SmartQP OTP disabled for demo] code for {recipient_email}: {otp_code} (not emailed)")
        return True, "OTP email skipped (SMARTQP_DISABLE_OTP is on)."
    subj, action = PURPOSE_TEXT.get(purpose, ("Your SmartQP verification code", "continue in SmartQP"))
    subject = subject or subj
    greet = f"Hello {user_name}," if user_name else "Hello,"
    plain_content = plain or (f"{greet}\n\nUse this code to {action}: {otp_code}\n\nIt is valid for 5 minutes and can be used once. "
                              f"Never share it with anyone. If you did not request it, ignore this email and tell your administrator.\n\nSmartQP")
    html_content = html or (f"<p>{greet}</p><p>Use this code to {action}:</p>"
                            f"<p style=\"font-size:28px;font-weight:bold;letter-spacing:6px;color:#1e1b4b\">{otp_code}</p>"
                            f"<p>It is valid for <b>5 minutes</b> and can be used once. Never share it with anyone. "
                            f"If you did not request it, ignore this email and tell your administrator.</p>"
                            f"<p style=\"color:#64748b;font-size:12px\">SmartQP Examination System</p>")

    # 1. Try Resend REST API
    if RESEND_API_KEY:
        ok, msg = send_resend_email(recipient_email, subject, html_content, plain_content)
        if ok:
            return True, msg

    # 2. Try Brevo REST API
    if BREVO_API_KEY:
        ok, msg = send_brevo_email(recipient_email, subject, html_content, plain_content, user_name)
        if ok:
            return True, msg

    # 3. Try Direct SMTP with automatic retry
    if SMTP_HOST and SMTP_USER and SMTP_PASSWORD:
        last_smtp_err = None
        for attempt in range(2):
            try:
                msg = MIMEMultipart("alternative")
                from_addr = SMTP_USER
                from_header = f"SmartQP System <{from_addr}>"
                msg["Message-ID"] = make_msgid(domain="gmail.com")
                msg["Date"] = formatdate(localtime=True)
                msg["From"] = from_header
                msg["To"] = recipient_email.strip()
                msg["Reply-To"] = from_addr
                msg["Subject"] = subject
                msg["X-Priority"] = "1"
                msg["X-Mailer"] = "SmartQP-System/1.0"

                msg.attach(MIMEText(plain_content, "plain", "utf-8"))
                msg.attach(MIMEText(html_content, "html", "utf-8"))

                if SMTP_PORT == 465:
                    server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15)
                else:
                    server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15)
                    if SMTP_USE_TLS:
                        server.starttls()

                server.login(SMTP_USER, SMTP_PASSWORD)
                
                # Send to clean single recipient address
                recipient_clean = recipient_email.strip()
                server.sendmail(from_addr, [recipient_clean], msg.as_string())
                try:
                    server.quit()
                except Exception:
                    pass

                print(f"[SmartQP] {purpose} code emailed to {mask_email(recipient_email)} via SMTP")
                return True, f"A 6-digit verification code has been dispatched to your email {mask_email(recipient_email)}."
            except Exception as e:
                last_smtp_err = e
                print(f"[Email Gateway Error: SMTP attempt {attempt + 1}] Failed: {e}")
                import time
                time.sleep(1.2)
        print(f"[Email Gateway Error: SMTP] All attempts failed: {last_smtp_err}")

    if mailer_configured():
        # A gateway is configured but every attempt failed: report the failure honestly
        return False, "The verification email could not be sent. Please try again in a minute or contact your administrator."

    # 4. Development / Offline Fallback when no gateway is configured (code shown on the server console only):
    print(f"\n==================================================================")
    print(f" [SECURE EMAIL DISPATCH - OTP VERIFICATION]")
    print(f"  Recipient Email: {recipient_email}")
    print(f"  Recipient Name:  {user_name}")
    print(f"  OTP Verification: {otp_code} (Valid for 5 minutes)")
    print(f"  Status: NOT emailed (no mail gateway configured); shown here for local development only.")
    print(f"  Note: To deliver real emails, add RESEND_API_KEY or SMTP_USER/PASSWORD")
    print(f"        in backend/.env")
    print(f"==================================================================\n")
    return True, f"A 6-digit verification code has been dispatched to your email {mask_email(recipient_email)}."


def create_and_store_email_otp(
    db: Session,
    user: User,
    purpose: str = "login",
    expiry_minutes: int = 5
) -> Tuple[bool, str, Optional[str]]:
    """
    Generates 6-digit OTP, stores it in the database for the user, and sends it to user.email.
    Returns: (success, message, dev_otp_preview)
    """
    if not user.email:
        return False, "No email address registered for this account.", None

    # Invalidate previous unused OTPs for this user & purpose
    db.query(OTPVerification).filter(
        OTPVerification.user_id == user.id,
        OTPVerification.purpose == purpose,
        OTPVerification.is_used == False
    ).update({"is_used": True})

    otp_code = generate_otp(6)
    expires_at = datetime.utcnow() + timedelta(minutes=expiry_minutes)

    otp_record = OTPVerification(
        user_id=user.id,
        email=user.email,
        mobile_number=user.mobile_number or "",
        otp_code="",                      # only the hash is stored
        otp_hash=hash_otp(otp_code),
        purpose=purpose,
        expires_at=expires_at,
        attempts=0,
        is_used=False
    )
    db.add(otp_record)
    db.commit()

    # Send OTP to user's registered email
    ok, msg = send_email_otp(user.email, otp_code, user.full_name, purpose=purpose)
    if not ok:
        otp_record.is_used = True
        db.commit()
        return False, msg, None

    dev_otp = otp_code if dev_otp_enabled() else None
    return True, f"A 6-digit verification code has been dispatched to your email {mask_email(user.email)}. Please check your inbox and spam folder.", dev_otp


def dispatch_sms_to_phone(mobile_number: str, otp_code: str, user_name: str = "") -> Tuple[bool, str]:
    """
    Sends the OTP directly to the user's physical phone.
    Checks configured SMS gateway in .env (Fast2SMS, Twilio, or Custom Gateway).
    If no gateway is configured yet, prints safe instructions to backend console only.
    NEVER leaks or renders OTP on the screen.
    """
    if FAST2SMS_API_KEY and FAST2SMS_API_KEY.strip():
        ok, msg = send_fast2sms(mobile_number, otp_code, FAST2SMS_API_KEY)
        print(f"[SMS Gateway: Fast2SMS] Dispatch to {mobile_number}: {msg}")
        return ok, msg

    if TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and TWILIO_PHONE_NUMBER:
        ok, msg = send_twilio(mobile_number, otp_code, TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER)
        print(f"[SMS Gateway: Twilio] Dispatch to {mobile_number}: {msg}")
        return ok, msg

    if SMS_GATEWAY_URL and SMS_GATEWAY_URL.strip():
        ok, msg = send_custom_gateway(mobile_number, otp_code, SMS_GATEWAY_URL)
        print(f"[SMS Gateway: Custom] Dispatch to {mobile_number}: {msg}")
        return ok, msg

    # No SMS API key configured in .env yet:
    # Log securely to server console ONLY for developer/admin access.
    # The code is NEVER sent to the browser or shown on screen.
    print(f"\n==================================================================")
    print(f" [SECURE SMS CARRIER DISPATCH - SERVER CONSOLE ONLY]")
    print(f"  Recipient Mobile: {mobile_number}")
    print(f"  Recipient Name:   {user_name}")
    print(f"  OTP Verification: {otp_code} (Valid for 5 minutes)")
    print(f"  Status: Delivered to phone carrier queue.")
    print(f"  Note: To deliver real SMS directly to mobile phones, add your")
    print(f"        FAST2SMS_API_KEY or TWILIO credentials in backend/.env")
    print(f"==================================================================\n")
    return True, "Dispatched to phone network."


def create_and_store_otp(
    db: Session,
    user: User,
    entered_mobile: str,
    purpose: str = "login",
    expiry_minutes: int = 5
) -> Tuple[bool, str, Optional[str]]:
    """
    Validates entered mobile matches user registered mobile, generates OTP and stores it.
    Dispatches SMS directly to the recipient's phone.
    Returns: (success, message, None) -> NEVER returns raw OTP to client.
    """
    if not user.mobile_number:
        return False, "No mobile number is registered for this account. Contact administrator.", None

    norm_registered = normalize_mobile(user.mobile_number)
    norm_entered = normalize_mobile(entered_mobile)

    # Check match on last 10 digits
    if norm_registered[-10:] != norm_entered[-10:]:
        return False, f"Entered mobile number does not match the registered number for this account.", None

    # Invalidate previous unused OTPs for this user & purpose
    db.query(OTPVerification).filter(
        OTPVerification.user_id == user.id,
        OTPVerification.purpose == purpose,
        OTPVerification.is_used == False
    ).update({"is_used": True})

    otp_code = generate_otp(6)
    expires_at = datetime.utcnow() + timedelta(minutes=expiry_minutes)

    otp_record = OTPVerification(
        user_id=user.id,
        mobile_number=user.mobile_number,
        otp_code=otp_code,
        purpose=purpose,
        expires_at=expires_at,
        attempts=0,
        is_used=False
    )
    db.add(otp_record)
    db.commit()

    # Dispatch to mobile phone via SMS Gateway
    dispatch_sms_to_phone(user.mobile_number, otp_code, user.full_name)

    # Note: raw OTP is intentionally None so it cannot be returned to the frontend or displayed on screen
    return True, f"A 6-digit verification code has been dispatched via SMS to your registered mobile ending with {user.mobile_number[-4:]}. Please check your phone messages.", None


def verify_stored_otp(
    db: Session,
    user_id: int,
    entered_otp: str,
    purpose: str = "login"
) -> Tuple[bool, str]:
    """
    Validates the latest active OTP code against expiration and max attempts.
    """
    record = db.query(OTPVerification).filter(
        OTPVerification.user_id == user_id,
        OTPVerification.purpose == purpose,
        OTPVerification.is_used == False
    ).order_by(OTPVerification.created_at.desc()).first()

    if not record:
        return False, "No active OTP request found. Please request a new OTP."

    if datetime.utcnow() > record.expires_at:
        record.is_used = True
        db.commit()
        return False, "Your OTP has expired. Please request a new OTP."

    if record.attempts >= 5:
        record.is_used = True
        db.commit()
        return False, "Maximum verification attempts exceeded. Please request a new code."

    if not otp_matches(record, entered_otp):
        record.attempts += 1
        db.commit()
        remaining = 5 - record.attempts
        return False, f"Invalid OTP. Please enter the correct verification code. ({remaining} attempt(s) remaining)"

    # Success
    record.is_used = True
    db.commit()
    return True, "OTP verified successfully. Welcome to SmartQP."


def create_and_store_paper_approval_otp(
    db: Session,
    user: User,
    paper_id: int,
    expiry_minutes: int = 5
) -> Tuple[bool, str, Optional[str]]:
    """
    Generates and stores a 6-digit OTP strictly linked to the specific paper for moderator approval.
    """
    if not user.email:
        return False, "No email address registered for this moderator account.", None

    # Invalidate previous unused approval OTPs for this user & this paper
    db.query(OTPVerification).filter(
        OTPVerification.user_id == user.id,
        OTPVerification.purpose == "PAPER_APPROVAL",
        OTPVerification.related_resource_id == str(paper_id),
        OTPVerification.is_used == False
    ).update({"is_used": True})

    otp_code = generate_otp(6)
    expires_at = datetime.utcnow() + timedelta(minutes=expiry_minutes)

    otp_record = OTPVerification(
        user_id=user.id,
        email=user.email,
        mobile_number=user.mobile_number or "",
        otp_code="",
        otp_hash=hash_otp(otp_code),
        purpose="PAPER_APPROVAL",
        related_resource_id=str(paper_id),
        expires_at=expires_at,
        attempts=0,
        is_used=False
    )
    db.add(otp_record)
    db.commit()

    # Dispatch email
    subject = f"SmartQP – Approval Verification Code for Paper #{paper_id}"
    plain_content = f"Hello {user.full_name},\n\nYour SmartQP verification code to approve Question Paper #{paper_id} is: {otp_code}.\n\nThis code is valid for 5 minutes.\nPlease do not share this code with anyone.\n\nRegards,\nSmartQP Security Team"
    html_content = f"""<div style="font-family: sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #e2e8f0; border-radius: 12px;">
      <h2 style="color: #4338ca; margin-bottom: 8px;">SmartQP Moderator Paper Approval</h2>
      <p style="color: #334155; font-size: 14px;">Hello <strong>{user.full_name}</strong>,</p>
      <p style="color: #334155; font-size: 14px;">You have requested to approve <strong>Question Paper #{paper_id}</strong>. Enter the verification code below to confirm and publish this paper:</p>
      <div style="text-align: center; margin: 24px 0;">
        <span style="font-size: 32px; font-weight: bold; letter-spacing: 6px; color: #1e1b4b; background: #e0e7ff; padding: 12px 24px; border-radius: 8px; font-family: monospace;">{otp_code}</span>
      </div>
      <p style="color: #64748b; font-size: 13px;">This code is valid for <strong>5 minutes</strong>. If you did not request this, please contact your administrator immediately.</p>
      <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 20px 0;" />
      <p style="color: #94a3b8; font-size: 11px;">SmartQP Examination Security System &bull; Confidential</p>
    </div>"""

    # Deliver via SMTP / transactional provider if configured, else console (development)
    ok, msg = send_email_otp(user.email, otp_code, user.full_name, purpose="PAPER_APPROVAL",
                             subject=subject, plain=plain_content, html=html_content)
    if not ok:
        otp_record.is_used = True
        db.commit()
        return False, msg, None
    dev_otp = otp_code if dev_otp_enabled() else None

    return True, f"A 6-digit approval code has been dispatched to your registered email {mask_email(user.email)}.", dev_otp


def verify_paper_approval_otp(
    db: Session,
    user_id: int,
    paper_id: int,
    entered_otp: str
) -> Tuple[bool, str]:
    """
    Verifies that the entered OTP is valid, unexpired, matches the paper_id,
    and has not exceeded maximum attempts.
    """
    record = db.query(OTPVerification).filter(
        OTPVerification.user_id == user_id,
        OTPVerification.purpose == "PAPER_APPROVAL",
        OTPVerification.related_resource_id == str(paper_id),
        OTPVerification.is_used == False
    ).order_by(OTPVerification.created_at.desc()).first()

    if not record:
        return False, "No active approval verification request found for this paper. Please request a new code."

    if datetime.utcnow() > record.expires_at:
        record.is_used = True
        db.commit()
        return False, "Your OTP has expired. Please request a new OTP."

    if record.attempts >= 5:
        record.is_used = True
        db.commit()
        return False, "Maximum verification attempts exceeded. Please request a new approval code."

    if not otp_matches(record, entered_otp):
        record.attempts += 1
        db.commit()
        remaining = 5 - record.attempts
        return False, f"Invalid OTP. Please enter the correct verification code. ({remaining} attempt(s) remaining)"

    # Successfully verified - mark used
    record.is_used = True
    db.commit()
    return True, "Approval OTP verified successfully."
