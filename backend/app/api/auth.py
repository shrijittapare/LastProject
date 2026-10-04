from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.security import OAuth2PasswordRequestForm
from typing import Dict, Any, Optional, List

from ..utils.auth import (
    create_access_token,
    get_current_user,
    DEMO_USERS,
    TokenResponse,
    LoginRequest,
    VALID_ROLES,
    ROLE_TELLER,
    ROLE_SUPERVISOR,
    ROLE_AUDITOR,
    ROLE_ADMIN,
    ACCESS_TOKEN_EXPIRE_MINUTES
)

router = APIRouter(prefix="/api/auth", tags=["authentication"])

@router.post("/token", response_model=TokenResponse)
async def login_for_access_token(payload: LoginRequest):
    """
    Authenticate user and issue a signed HS256 JWT access token.
    Pre-configured demo users available:
    - teller_alice / password123 (role: teller)
    - supervisor_bob / password123 (role: supervisor)
    - auditor_carol / password123 (role: auditor)
    - admin_root / password123 (role: admin)
    """
    username = payload.username.strip()
    password = payload.password

    user_record = DEMO_USERS.get(username)
    if not user_record or user_record["password"] != password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    claims = {
        "sub": user_record["sub"],
        "username": username,
        "role": user_record["role"],
        "name": user_record["name"]
    }
    token = create_access_token(claims)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in_seconds=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_id=user_record["sub"],
        username=username,
        role=user_record["role"],
        name=user_record["name"]
    )


@router.post("/oauth2-token", response_model=TokenResponse)
async def oauth2_token(form_data: OAuth2PasswordRequestForm = Depends()):
    """OAuth2 password form compatible endpoint for OpenAPI docs"""
    return await login_for_access_token(LoginRequest(username=form_data.username, password=form_data.password))


@router.post("/demo-token", response_model=TokenResponse)
async def generate_demo_token(
    role: str = Query("teller", description="Role to generate token for: teller, supervisor, auditor, admin"),
    username: Optional[str] = Query(None, description="Custom username or identifier")
):
    """
    **[Research Endpoint]** Instantly mint a signed JWT for testing specific RBAC roles
    without manual password entry.
    """
    role_norm = role.lower().strip()
    if role_norm not in VALID_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role '{role}'. Allowed: {sorted(list(VALID_ROLES))}"
        )

    target_user = None
    if username and username in DEMO_USERS:
        target_user = DEMO_USERS[username]
    else:
        # Pick the standard demo user for this role
        for u in DEMO_USERS.values():
            if u["role"] == role_norm:
                target_user = u
                break

    if not target_user:
        target_user = {
            "sub": f"usr_{role_norm}_demo",
            "name": f"Demo {role_norm.capitalize()} User",
            "role": role_norm
        }

    uname = username or f"{role_norm}_user"
    claims = {
        "sub": target_user["sub"],
        "username": uname,
        "role": role_norm,
        "name": target_user.get("name", f"Demo {role_norm}")
    }
    token = create_access_token(claims)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in_seconds=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_id=target_user["sub"],
        username=uname,
        role=role_norm,
        name=target_user.get("name", f"Demo {role_norm}")
    )


@router.get("/me")
async def get_current_user_profile(user: Dict[str, Any] = Depends(get_current_user)):
    """Return the profile and permissions of the currently authenticated JWT bearer"""
    return {
        "authenticated": True,
        "user_id": user["sub"],
        "role": user["role"],
        "name": user["name"],
        "username": user.get("username")
    }


@router.get("/demo-users")
async def list_demo_users():
    """List available demo credentials for easy research evaluation and frontend testing"""
    return [
        {
            "username": uname,
            "role": uinfo["role"],
            "name": uinfo["name"],
            "default_password": uinfo["password"]
        }
        for uname, uinfo in DEMO_USERS.items()
    ]
