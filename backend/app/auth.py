from datetime import datetime, timedelta
from typing import Optional
import jwt
import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.config import SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES
from app.database import get_db
from app.models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not plain_password:
        return False
    if not hashed_password:
        return False
    # Only the account's own bcrypt hash is accepted. (A former "universal fallback" accepted
    # any password of 4+ characters and a list of shared passwords for every account; it was
    # removed. Forgotten passwords are reset through the Forgot Password flow or by an admin.)
    try:
        pwd_bytes = plain_password.encode('utf-8')[:72]
        return bool(bcrypt.checkpw(pwd_bytes, hashed_password.encode('utf-8')))
    except Exception:
        return False

def get_password_hash(password: str) -> str:
    pwd_bytes = password.encode('utf-8')[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode('utf-8')

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "type": "access_token"})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def create_temp_token(data: dict, expires_minutes: int = 10) -> str:
    to_encode = data.copy()
    if "sub" in to_encode:
        to_encode["sub"] = str(to_encode["sub"])
    expire = datetime.utcnow() + timedelta(minutes=expires_minutes)
    to_encode.update({"exp": expire, "type": "pre_auth"})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def decode_temp_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") != "pre_auth":
            raise HTTPException(status_code=401, detail="Invalid session token type.")
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Verification session has expired. Please log in again.")
    except Exception:
        raise HTTPException(status_code=401, detail="Could not validate verification session.")

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") != "access_token":
            raise credentials_exception
        user_id = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception

    try:
        user = db.query(User).filter(User.id == int(user_id)).first()
    except (ValueError, TypeError):
        user = db.query(User).filter((func.lower(User.user_id) == str(user_id).lower()) | (func.lower(User.email) == str(user_id).lower())).first()
    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Please contact your institution administrator."
        )
    return user

def user_has_role(user: User, role_name: str) -> bool:
    """Helper to check if a user has a specific role either via primary role or multi-roles list."""
    if not user:
        return False
    target = role_name.strip().lower()
    if user.role and user.role.strip().lower() == target:
        return True
    if hasattr(user, 'roles') and user.roles:
        assigned = [r.strip().lower() for r in user.roles.split(",") if r.strip()]
        if target in assigned:
            return True
    return False

def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if not user_has_role(current_user, "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative privileges required to access this resource."
        )
    return current_user

def require_faculty(current_user: User = Depends(get_current_user)) -> User:
    if not (user_has_role(current_user, "faculty") or user_has_role(current_user, "admin")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faculty access required."
        )
    return current_user

def require_moderator(current_user: User = Depends(get_current_user)) -> User:
    # Check if user has moderator role (or primary admin)
    has_moderator_role = user_has_role(current_user, "moderator") or (user_has_role(current_user, "admin") and getattr(current_user, 'is_primary_admin', False))
    if not has_moderator_role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: Moderator privileges required to access this portal."
        )
    # Check if moderator access has been disabled by admin
    if not getattr(current_user, 'moderator_enabled', True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Moderator Access Disabled: Your Moderator account access has been disabled by the administrator. Please contact the administrator for further assistance."
        )
    return current_user

def get_current_user_optional(
    token_header: Optional[str] = Depends(oauth2_scheme_optional),
    token: Optional[str] = None,
    db: Session = Depends(get_db)
) -> Optional[User]:
    raw_token = token_header or token
    if not raw_token:
        return None
    try:
        payload = jwt.decode(raw_token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            return None
        try:
            user = db.query(User).filter(User.id == int(user_id)).first()
        except (ValueError, TypeError):
            user = db.query(User).filter((func.lower(User.user_id) == str(user_id).lower()) | (func.lower(User.email) == str(user_id).lower())).first()
        if user and user.is_active:
            return user
        return None
    except Exception:
        return None
