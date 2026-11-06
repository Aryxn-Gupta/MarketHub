"""Security utilities for password hashing and JWT access tokens."""

import os
import uuid
import hashlib
import warnings
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
import jwt
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

warnings.filterwarnings("ignore", category=jwt.InsecureKeyLengthWarning)

env_path = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(dotenv_path=env_path)
load_dotenv()

# Standardize secret key variable with fallback compatibility for SECRET_KEY
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or os.getenv("SECRET_KEY")
if not JWT_SECRET_KEY:
    raise RuntimeError(
        "JWT secret key is missing in backend/.env. "
        "Please configure JWT_SECRET_KEY (or SECRET_KEY) with a secure random key."
    )

ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

password_hash = PasswordHash.recommended()


def hash_password(plain_password: str) -> str:
    """Securely hash a plaintext password using Argon2."""
    return password_hash.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against its Argon2 hash."""
    return password_hash.verify(plain_password, hashed_password)


def create_access_token(user_id: int) -> str:
    """Generate a signed JWT access token containing subject, issued-at, expiration, and unique JTI."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expire,
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=ALGORITHM)


def compute_token_hash(token: str) -> str:
    """Compute SHA-256 digest of token string to avoid storing raw bearer tokens."""
    return hashlib.sha256(token.strip().encode("utf-8")).hexdigest()


def revoke_token(token: str, db: Session | None = None) -> None:
    """Add a token to the persistent database revocation blocklist when a user logs out.

    Stores SHA-256 token hash and JTI rather than raw bearer tokens.
    Automatically purges expired revocation records.
    """
    if not token or not isinstance(token, str):
        return

    from database import SessionLocal
    from models import RevokedToken

    token_str = token.strip()
    token_hash = compute_token_hash(token_str)

    jti = None
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    try:
        unverified = jwt.decode(token_str, options={"verify_signature": False, "verify_exp": False})
        jti = unverified.get("jti")
        exp = unverified.get("exp")
        if exp:
            expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)
    except Exception:
        pass

    def _execute_revoke(session: Session) -> None:
        try:
            filters = [RevokedToken.token_hash == token_hash]
            if jti:
                filters.append(RevokedToken.jti == jti)
            from sqlalchemy import or_
            existing = session.query(RevokedToken).filter(or_(*filters)).first()
            if not existing:
                revoked_record = RevokedToken(
                    jti=jti,
                    token_hash=token_hash,
                    expires_at=expires_at,
                )
                session.add(revoked_record)

            # Purge expired revoked tokens to prevent unbounded table growth
            now_dt = datetime.now(timezone.utc)
            session.query(RevokedToken).filter(RevokedToken.expires_at < now_dt).delete()
            session.commit()
        except Exception:
            session.rollback()
            raise

    if db is not None:
        _execute_revoke(db)
    else:
        with SessionLocal() as session:
            _execute_revoke(session)


def is_token_revoked(token: str, db: Session | None = None) -> bool:
    """Check if a token was previously revoked in the persistent database."""
    if not token or not isinstance(token, str):
        return False

    from database import SessionLocal
    from models import RevokedToken
    from sqlalchemy import or_

    token_str = token.strip()
    token_hash = compute_token_hash(token_str)

    jti = None
    try:
        unverified = jwt.decode(token_str, options={"verify_signature": False, "verify_exp": False})
        jti = unverified.get("jti")
    except Exception:
        pass

    def _execute_check(session: Session) -> bool:
        filters = [RevokedToken.token_hash == token_hash]
        if jti:
            filters.append(RevokedToken.jti == jti)
        return session.query(RevokedToken).filter(or_(*filters)).first() is not None

    if db is not None:
        return _execute_check(db)
    else:
        with SessionLocal() as session:
            return _execute_check(session)


def decode_access_token(token: str, db: Session | None = None) -> dict:
    """Validate token signature, expiration date, and persistent revocation status."""
    if is_token_revoked(token, db=db):
        raise jwt.InvalidTokenError("Token has been revoked")
    return jwt.decode(token, JWT_SECRET_KEY, algorithms=[ALGORITHM])
