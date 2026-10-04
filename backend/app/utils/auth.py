"""
Authentication & Role-Based Access Control (RBAC) Module
ChequeShield CTS-2010 Research Prototype

Implements:
1. Minimal JWT issuance & verification (HS256)
2. Role hierarchy:
   - 'teller': standard cheque intake, OCR extraction, trigger fraud scoring
   - 'supervisor': teller privileges + manual review decision overrides, specimen enrollment
   - 'auditor': view audit logs, cryptographic hash chain verification, compliance reporting
   - 'admin': superuser access to all operational and audit endpoints
3. Verified reviewer identity extraction (reviewer_id_jwt)
4. Configurable enforcement (strict by default, supports graceful research fallbacks)
"""

import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from jose import jwt, JWTError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, OAuth2PasswordBearer
from pydantic import BaseModel

# Configuration
SECRET_KEY = os.environ.get("JWT_SECRET", "chequeshield_cts_secure_research_secret_key_2026")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", 60 * 24))  # 24 hours
AUTH_ENFORCE = os.environ.get("AUTH_ENFORCE", "true").lower() in ("true", "1", "yes")

# Known roles
ROLE_TELLER = "teller"
ROLE_SUPERVISOR = "supervisor"
ROLE_AUDITOR = "auditor"
ROLE_ADMIN = "admin"

VALID_ROLES = {ROLE_TELLER, ROLE_SUPERVISOR, ROLE_AUDITOR, ROLE_ADMIN}

# Demo credentials for academic / clearing house testing
DEMO_USERS: Dict[str, Dict[str, str]] = {
    "teller_alice": {
        "password": "password123",
        "role": ROLE_TELLER,
        "name": "Alice Teller (Intake Ops)",
        "sub": "usr_teller_001"
    },
    "supervisor_bob": {
        "password": "password123",
        "role": ROLE_SUPERVISOR,
        "name": "Bob Supervisor (Branch Manager)",
        "sub": "usr_super_002"
    },
    "auditor_carol": {
        "password": "password123",
        "role": ROLE_AUDITOR,
        "name": "Carol Auditor (Risk & Compliance)",
        "sub": "usr_audit_003"
    },
    "admin_root": {
        "password": "password123",
        "role": ROLE_ADMIN,
        "name": "Clearing House Administrator",
        "sub": "usr_admin_000"
    }
}

# Bearer security schemes
http_bearer_scheme = HTTPBearer(auto_error=False)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user_id: str
    username: str
    role: str
    name: str


class LoginRequest(BaseModel):
    username: str
    password: str


def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Encodes claims into a signed HS256 JWT.
    Standard claims:
      sub: unique user ID
      role: teller | supervisor | auditor | admin
      name: human-readable user name
      exp: UTC timestamp
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire, "iat": datetime.utcnow()})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Dict[str, Any]:
    """
    Decodes and validates a JWT token.
    Raises HTTPException(401) on invalid signature or expiration.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials / invalid token signature",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user(
    auth_header: Optional[HTTPAuthorizationCredentials] = Depends(http_bearer_scheme),
    oauth_token: Optional[str] = Depends(oauth2_scheme)
) -> Dict[str, Any]:
    """
    Extracts and authenticates the user from Authorization: Bearer <token>.
    If AUTH_ENFORCE is False and no token is supplied, returns a fallback demo user.
    """
    token = None
    if auth_header and auth_header.credentials:
        token = auth_header.credentials
    elif oauth_token:
        token = oauth_token

    if not token:
        if not AUTH_ENFORCE:
            # Research/testing fallback when auth enforcement is disabled
            return {
                "sub": "system_user",
                "role": ROLE_ADMIN,
                "name": "Default Test User",
                "username": "system"
            }
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided. Expected Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload: missing subject ('sub')",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {
        "sub": user_id,
        "role": payload.get("role", ROLE_TELLER),
        "name": payload.get("name", "Unknown"),
        "username": payload.get("username", user_id)
    }


def require_role(*allowed_roles: str):
    """
    FastAPI Dependency Factory for Role-Based Access Control.
    Role 'admin' has superuser access to all endpoints.
    
    Usage:
        @router.post("/review-decision")
        async def review(..., user = Depends(require_role("supervisor", "auditor"))):
    """
    def role_checker(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        user_role = user.get("role", "")
        # Admin is universally authorized
        if user_role == ROLE_ADMIN or user_role in allowed_roles:
            return user
        
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access forbidden: user role '{user_role}' lacks required permissions. Required one of: {list(allowed_roles)}"
        )
    return role_checker
