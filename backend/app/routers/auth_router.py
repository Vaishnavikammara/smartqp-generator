from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models import User
from app.schemas import (
    UserCreate, UserLogin, UserOut, TokenResponse,
    ForgotPasswordRequest, ApiKeyUpdateRequest,
    UserLoginStep1Request, LoginStep1Response,
    SendOtpRequest, VerifyOtpRequest, ResendOtpRequest,
    FirstLoginChangePasswordRequest, InitialAdminSetupRequest,
    ForgotPasswordOtpRequest, ForgotPasswordVerifyRequest, ForgotPasswordResetRequest, ChangePasswordRequest
)
from app.auth import (
    get_password_hash, verify_password, create_access_token,
    create_temp_token, decode_temp_token, get_current_user, user_has_role
)
from app.services.otp_service import (
    create_and_store_otp, verify_stored_otp, mask_mobile, normalize_mobile,
    mask_email, send_email_otp, create_and_store_email_otp
)
from app.services.gemini_client import GeminiClient
from app.services import otp_service
import os
import re
from typing import Optional

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

@router.get("/admin/status")
def get_admin_status(db: Session = Depends(get_db)):
    """Check if any administrator account has been set up."""
    admin_count = db.query(User).filter(User.role == "admin").count()
    return {"has_admin": admin_count > 0}


@router.post("/admin/setup-initial")
def setup_initial_admin(req: InitialAdminSetupRequest, db: Session = Depends(get_db)):
    """
    Creates the first initial primary administrator. Once an administrator exists,
    public registration is locked and new administrators must be created by an authenticated
    administrator inside the Admin Portal.
    """
    admin_count = db.query(User).filter(User.role == "admin").count()
    if admin_count > 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: An administrator account is already configured. New administrators must be created by an existing administrator inside the Admin Portal."
        )

    # Check email or user_id uniqueness case-insensitively
    existing_email = db.query(User).filter(func.lower(User.email) == req.email.strip().lower()).first()
    if existing_email:
        raise HTTPException(status_code=400, detail="An account with this email already exists.")
    
    existing_uid = db.query(User).filter(func.lower(User.user_id) == req.user_id.strip().lower()).first()
    if existing_uid:
        raise HTTPException(status_code=400, detail="This Admin User ID is already taken. Please choose another ID.")

    admin_user = User(
        user_id=req.user_id.strip(),
        email=req.email.strip(),
        full_name=req.full_name.strip(),
        institute_name=req.institute_name.strip(),
        department=req.department.strip() if req.department else "Academic Administration",
        role="admin",
        is_primary_admin=True,
        mobile_number=req.mobile_number.strip(),
        is_active=True,
        is_first_login=False,
        hashed_password=get_password_hash(req.password)
    )
    db.add(admin_user)
    db.commit()
    db.refresh(admin_user)

    access_token = create_access_token(data={
        "sub": str(admin_user.id),
        "email": admin_user.email,
        "role": admin_user.role,
        "user_id": admin_user.user_id,
        "name": admin_user.full_name
    })

    return {
        "status": "success",
        "message": f"Administrator account '{admin_user.full_name}' ({admin_user.user_id}) created successfully!",
        "user_id": admin_user.user_id,
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": admin_user.id,
            "user_id": admin_user.user_id,
            "email": admin_user.email,
            "full_name": admin_user.full_name,
            "institute_name": admin_user.institute_name,
            "department": admin_user.department,
            "role": admin_user.role,
            "is_primary_admin": True,
            "mobile_number": admin_user.mobile_number,
            "is_active": admin_user.is_active,
            "is_first_login": False,
            "created_at": admin_user.created_at.isoformat() if admin_user.created_at else None
        }
    }


@router.post("/login-step1", response_model=LoginStep1Response)
def login_step1(req: UserLoginStep1Request, db: Session = Depends(get_db)):
    """
    Step 1: Verify User ID / Email and Password for the appropriate portal (Admin or Faculty).
    Checks account status and first-login requirements.
    For initial primary admin: direct login with NO OTP verification.
    For secondary admins and faculty: email OTP verification is required.
    """
    login_id = req.user_id_or_email.strip().lower()
    login_id_compact = login_id.replace(" ", "")
    user = db.query(User).filter(
        (func.lower(User.email) == login_id) |
        (func.lower(User.user_id) == login_id) |
        (func.lower(User.full_name) == login_id) |
        (func.lower(func.replace(User.full_name, " ", "")) == login_id_compact)
    ).first()

    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials. Please verify your User ID / Email and password."
        )

    # Role & Portal enforcement
    portal_type = (req.portal or "faculty").lower().strip()
    if portal_type == "moderator":
        has_mod = user_has_role(user, "moderator") or (user.role == "admin" and getattr(user, 'is_primary_admin', False))
        if not has_mod:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access Denied: This account does not possess moderator credentials. Please use the Faculty Login portal."
            )
        if not getattr(user, 'moderator_enabled', True):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Moderator Access Disabled: Your Moderator account access has been disabled by the administrator. Please contact the administrator for further assistance."
            )
    elif portal_type == "admin":
        if not user_has_role(user, "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access Denied: This account does not possess administrator credentials. Please use the Faculty Login portal."
            )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated by the institution. Please contact the administrator."
        )

    # Demo switch (SMARTQP_DISABLE_OTP=true): issue the JWT directly, no OTP and no email
    from app.config import otp_disabled
    if otp_disabled():
        if user.is_first_login:
            user.is_first_login = False
            db.commit()
            db.refresh(user)
        active_role = "moderator" if portal_type == "moderator" else ("admin" if portal_type == "admin" else user.role)
        token = create_access_token(data={
            "sub": str(user.id), "email": user.email, "role": active_role,
            "roles": getattr(user, "roles", user.role), "moderator_enabled": getattr(user, "moderator_enabled", True),
            "user_id": user.user_id, "name": user.full_name
        })
        return {
            "status": "success", "access_token": token, "token_type": "bearer",
            "user": {
                "id": user.id, "user_id": user.user_id, "email": user.email, "full_name": user.full_name,
                "institute_name": user.institute_name, "department": user.department, "role": active_role,
                "roles": getattr(user, "roles", user.role), "moderator_enabled": getattr(user, "moderator_enabled", True),
                "is_primary_admin": getattr(user, "is_primary_admin", False), "mobile_number": user.mobile_number,
                "is_active": user.is_active, "is_first_login": False,
                "created_at": user.created_at.isoformat() if user.created_at else None,
            },
            "role": active_role,
        }

    # Mandatory OTP verification for ALL users (Admin, Faculty, Moderator) on every login
    if portal_type == "admin":
        purpose = "admin_login"
    elif portal_type == "moderator":
        purpose = "moderator_login"
    else:
        purpose = "login"

    ok, msg, dev_otp = create_and_store_email_otp(
        db=db,
        user=user,
        purpose=purpose,
        expiry_minutes=5
    )

    if not ok:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=msg)

    temp_token = create_temp_token({
        "sub": str(user.id),
        "user_id": user.user_id,
        "email": user.email,
        "role": user.role,
        "portal": portal_type,
        "stage": "otp_verification"
    })

    return {
        "status": "requires_otp",
        "temp_token": temp_token,
        "masked_email": mask_email(user.email),
        "masked_mobile": mask_mobile(user.mobile_number),
        "user_id": user.user_id or str(user.id),
        "full_name": user.full_name,
        "role": "moderator" if portal_type == "moderator" else user.role,
        "roles": getattr(user, 'roles', user.role),
        "moderator_enabled": getattr(user, 'moderator_enabled', True),
        "is_primary_admin": getattr(user, 'is_primary_admin', False),
        "is_first_login": user.is_first_login,
        "dev_otp": dev_otp
    }


def _login_purpose(portal: Optional[str]) -> str:
    return {"admin": "admin_login", "moderator": "moderator_login"}.get((portal or "faculty").lower(), "login")


def _otp_session(temp_token: str, db: Session):
    """Validates a login OTP session token and returns (payload, user)."""
    payload = decode_temp_token(temp_token)
    if payload.get("stage") != "otp_verification":
        raise HTTPException(status_code=401, detail="Invalid verification session. Please sign in again.")
    user = db.query(User).filter(User.id == int(payload.get("sub"))).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid verification session. Please sign in again.")
    return payload, user


def _resend(db: Session, user: User, purpose: str):
    age = otp_service.recent_otp_seconds(db, user.id, purpose)
    if age is not None and age < otp_service.OTP_RESEND_COOLDOWN_SECONDS:
        raise HTTPException(status_code=429, detail=f"Please wait {int(otp_service.OTP_RESEND_COOLDOWN_SECONDS - age) + 1} seconds before requesting a new code.")
    ok, msg, dev_otp = create_and_store_email_otp(db=db, user=user, purpose=purpose, expiry_minutes=5)
    if not ok:
        raise HTTPException(status_code=503, detail=msg)
    return {"status": "otp_sent", "message": msg, "masked_email": mask_email(user.email), "dev_otp": dev_otp}


@router.post("/resend-otp")
def resend_otp(req: ResendOtpRequest, db: Session = Depends(get_db)):
    """Sends a new 6-digit sign-in code to the user's registered email (purpose fixed by the session's portal)."""
    payload, user = _otp_session(req.temp_token, db)
    return _resend(db, user, _login_purpose(payload.get("portal")))


@router.post("/send-otp")
def send_otp(req: SendOtpRequest, db: Session = Depends(get_db)):
    """Same as resend-otp; kept for older clients. The code always goes to the registered email."""
    payload, user = _otp_session(req.temp_token, db)
    return _resend(db, user, _login_purpose(payload.get("portal")))


@router.post("/verify-otp", response_model=TokenResponse)
def verify_otp(req: VerifyOtpRequest, db: Session = Depends(get_db)):
    """
    Step 2: Verify the 6-digit OTP code sent to the registered email address.
    Issues permanent JWT authentication token upon successful verification.
    """
    payload, user = _otp_session(req.temp_token, db)
    # The purpose comes from the signed session (portal chosen at step 1), never from the client
    success, message = verify_stored_otp(db=db, user_id=user.id, entered_otp=req.otp_code,
                                         purpose=_login_purpose(payload.get("portal")))
    if not success:
        raise HTTPException(status_code=400, detail=message)

    # Check moderator status if logging into moderator portal
    portal = payload.get("portal")
    if portal == "moderator":
        if not getattr(user, "moderator_enabled", True):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Moderator Access Disabled: Your Moderator account access has been disabled by the administrator. Please contact the administrator for further assistance."
            )

    # Automatically clear first_login flag upon successful OTP authentication
    if user.is_first_login:
        user.is_first_login = False
        db.commit()
        db.refresh(user)

    # Issue access token with roles and moderator status
    active_role = "moderator" if portal == "moderator" else ("admin" if portal == "admin" and user_has_role(user, "admin") else user.role)
    token = create_access_token(data={
        "sub": str(user.id),
        "email": user.email,
        "role": active_role,
        "roles": getattr(user, "roles", user.role),
        "moderator_enabled": getattr(user, "moderator_enabled", True),
        "user_id": user.user_id,
        "name": user.full_name
    })

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user
    }


@router.post("/first-login-change-password")
def first_login_change_password(req: FirstLoginChangePasswordRequest, db: Session = Depends(get_db)):
    """
    Faculty first login requirement: Force change of initial temporary password
    before proceeding to mobile OTP verification.
    """
    payload = decode_temp_token(req.temp_token)
    if payload.get("stage") != "first_login_password_change":
        raise HTTPException(status_code=400, detail="Invalid session stage for password change.")

    if req.new_password != req.confirm_password:
        raise HTTPException(status_code=400, detail="New password and confirm password do not match.")
    _check_password_policy(req.new_password)

    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise HTTPException(status_code=404, detail="User account not found.")

    user.hashed_password = get_password_hash(req.new_password)
    user.is_first_login = False
    db.commit()

    # The new password is saved; signing in still requires the code sent to the registered email.
    portal = payload.get("portal") or "faculty"
    ok, msg, dev_otp = create_and_store_email_otp(db=db, user=user, purpose=_login_purpose(portal), expiry_minutes=5)
    if not ok:
        raise HTTPException(status_code=503, detail=msg)
    temp_token = create_temp_token({"sub": str(user.id), "user_id": user.user_id, "email": user.email, "role": user.role,
                                    "portal": portal, "stage": "otp_verification"})
    return {
        "status": "requires_otp",
        "message": "Password changed. Enter the verification code sent to your registered email to sign in.",
        "temp_token": temp_token,
        "masked_email": mask_email(user.email),
        "dev_otp": dev_otp,
    }


# Legacy direct login endpoint (kept for backward compatibility with existing tests)
@router.post("/login", response_model=TokenResponse)
def login(creds: UserLogin, db: Session = Depends(get_db)):
    """Disabled: it issued a token on a password alone. Sign-in always needs the emailed OTP
    (POST /api/auth/login-step1 then /api/auth/verify-otp)."""
    raise HTTPException(status_code=status.HTTP_410_GONE,
                        detail="Password-only sign-in is disabled. Use /api/auth/login-step1 and verify the emailed code.")
    login_id = creds.email.strip().lower()
    user = db.query(User).filter(
        (func.lower(User.email) == login_id) | (func.lower(User.user_id) == login_id)
    ).first()
    if not user or not verify_password(creds.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect credentials. Please verify your User ID/Email and password."
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Please contact the administrator."
        )

    token = create_access_token(data={
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "user_id": user.user_id,
        "name": user.full_name
    })
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user
    }


def _pw_fingerprint(user: User) -> str:
    """Opaque digest of the current password hash; changes whenever the password changes."""
    import hashlib
    return hashlib.sha256(("smartqp-reset:" + (user.hashed_password or "")).encode()).hexdigest()[:16]


def _check_password_policy(pw: str):
    if len(pw or "") < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters and contain both letters and numbers.")


_RESET_GENERIC = ("If an account is registered with these details, a 6-digit code has been sent to its registered "
                  "email address. The code is valid for 10 minutes.")


@router.post("/forgot-password")
def forgot_password_legacy():
    """Disabled: it reset a password from an email address alone, with no verification."""
    raise HTTPException(status_code=status.HTTP_410_GONE,
                        detail="Use /api/auth/forgot-password/request-otp, then verify-otp, then reset.")


@router.post("/forgot-password/request-otp")
def forgot_password_request_otp(req: ForgotPasswordOtpRequest, db: Session = Depends(get_db)):
    """Step 1: send a password-reset code to the account's REGISTERED email. The reply is the same whether
    or not the account exists, so the endpoint cannot be used to discover registered users."""
    ident = req.user_id_or_email.strip().lower()
    user = db.query(User).filter((func.lower(User.email) == ident) | (func.lower(User.user_id) == ident)).first()
    reset_token = create_temp_token({"sub": "0", "ident": ident, "stage": "password_reset_otp"}, expires_minutes=15)
    dev_otp = None
    if user and user.is_active and user.email:
        age = otp_service.recent_otp_seconds(db, user.id, "password_reset")
        if age is not None and age < otp_service.OTP_RESEND_COOLDOWN_SECONDS:
            raise HTTPException(status_code=429, detail=f"Please wait {int(otp_service.OTP_RESEND_COOLDOWN_SECONDS - age) + 1} seconds before requesting a new code.")
        ok, msg, dev_otp = create_and_store_email_otp(db=db, user=user, purpose="password_reset", expiry_minutes=10)
        if not ok:
            raise HTTPException(status_code=503, detail=msg)
        reset_token = create_temp_token({"sub": str(user.id), "ident": ident, "stage": "password_reset_otp"}, expires_minutes=15)
    return {"status": "otp_sent", "message": _RESET_GENERIC, "reset_token": reset_token, "dev_otp": dev_otp}


@router.post("/forgot-password/verify-otp")
def forgot_password_verify_otp(req: ForgotPasswordVerifyRequest, db: Session = Depends(get_db)):
    """Step 2: check the emailed code. Returns a short-lived session that allows exactly one password reset."""
    payload = decode_temp_token(req.reset_token)
    if payload.get("stage") != "password_reset_otp":
        raise HTTPException(status_code=401, detail="Invalid reset session. Please start again.")
    uid = int(payload.get("sub") or 0)
    user = db.query(User).filter(User.id == uid).first() if uid else None
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired code. Please request a new one.")
    ok, message = verify_stored_otp(db=db, user_id=user.id, entered_otp=req.otp_code, purpose="password_reset")
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    session = create_temp_token({"sub": str(user.id), "stage": "password_reset_verified",
                                 "pwv": _pw_fingerprint(user)}, expires_minutes=10)
    return {"status": "verified", "reset_session": session, "masked_email": mask_email(user.email)}


@router.post("/forgot-password/reset")
def forgot_password_reset(req: ForgotPasswordResetRequest, db: Session = Depends(get_db)):
    """Step 3: set the new password (once per verified code)."""
    payload = decode_temp_token(req.reset_session)
    if payload.get("stage") != "password_reset_verified":
        raise HTTPException(status_code=401, detail="Invalid reset session. Please start again.")
    user = db.query(User).filter(User.id == int(payload.get("sub") or 0)).first()
    # pwv binds the session to the password it replaces, so it cannot be replayed after a reset
    if not user or _pw_fingerprint(user) != payload.get("pwv"):
        raise HTTPException(status_code=401, detail="This reset session has already been used or has expired. Please start again.")
    if req.new_password != req.confirm_password:
        raise HTTPException(status_code=400, detail="New password and confirm password do not match.")
    _check_password_policy(req.new_password)
    user.hashed_password = get_password_hash(req.new_password)
    user.is_first_login = False
    db.commit()
    return {"status": "success", "message": "Your password has been reset. Sign in with your new password and the emailed code."}


@router.post("/change-password")
def change_password(req: ChangePasswordRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Signed-in users change their own password; the current password is required."""
    if not verify_password(req.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if req.new_password != req.confirm_password:
        raise HTTPException(status_code=400, detail="New password and confirm password do not match.")
    if req.new_password == req.current_password:
        raise HTTPException(status_code=400, detail="New password must be different from the current password.")
    _check_password_policy(req.new_password)
    current_user.hashed_password = get_password_hash(req.new_password)
    db.commit()
    return {"status": "success", "message": "Password updated successfully."}


@router.get("/me", response_model=UserOut)
def get_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/api-key")
def update_api_key(req: ApiKeyUpdateRequest, current_user: User = Depends(get_current_user)):
    os.environ["GEMINI_API_KEY"] = req.gemini_api_key
    if req.gemini_model:
        os.environ["GEMINI_MODEL"] = req.gemini_model

    client = GeminiClient(api_key=req.gemini_api_key, model_name=req.gemini_model)
    return client.verify_connection()


@router.get("/api-key/status")
def get_api_key_status(current_user: User = Depends(get_current_user)):
    client = GeminiClient()
    return client.verify_connection()
