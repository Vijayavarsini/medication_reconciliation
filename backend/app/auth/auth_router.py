from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from backend.app.auth.user_service import (
    create_user,
    authenticate_user,
    authenticate_patient,
    get_user_by_username,
    list_available_doctors,
)
from backend.app.auth.jwt_handler import create_access_token, create_refresh_token, decode_token
from backend.app.auth.dependencies import get_current_user, require_role
from backend.app.auth.security import hash_password, verify_password
from backend.app.db.database import sessions_collection
from backend.app.schemas.auth import (
    UserCreate,
    UserLogin,
    TokenRefreshRequest,
    AuthTokens,
)
from backend.app.config import REFRESH_TOKEN_EXPIRE_DAYS, ACCESS_TOKEN_EXPIRE_MINUTES
from uuid import uuid4

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _build_tokens(
    username: str,
    role: str,
    session_id: str,
    subject_id: int | None = None,
    hadm_id: int | None = None,
):
    payload = {"sub": username, "role": role, "sid": session_id}
    if role == "patient":
        payload["subject_id"] = subject_id
        payload["hadm_id"] = hadm_id

    access_token = create_access_token(payload)
    refresh_token = create_refresh_token(payload)
    return access_token, refresh_token


async def _create_session(
    username: str,
    role: str,
    subject_id: int | None = None,
    hadm_id: int | None = None,
):
    session_id = str(uuid4())
    access_token, refresh_token = _build_tokens(
        username,
        role,
        session_id,
        subject_id=subject_id,
        hadm_id=hadm_id,
    )

    access_payload = decode_token(access_token)
    refresh_payload = decode_token(refresh_token)

    await sessions_collection.insert_one(
        {
            "session_id": session_id,
            "username": username,
            "role": role,
            "subject_id": subject_id,
            "hadm_id": hadm_id,
            "access_jti": access_payload.get("jti"),
            "refresh_jti": refresh_payload.get("jti"),
            "refresh_token_hash": hash_password(refresh_token),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "expires_at": datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
            "revoked": False,
            "revoked_at": None,
        }
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "role": role,
        "username": username,
        "subject_id": subject_id,
        "hadm_id": hadm_id,
    }


@router.post("/signup")
async def signup(user: UserCreate):
    """
    Create user account for clinicians only.
    
    Patients authenticate directly via admissions.csv and do not create accounts.
    """
    result = await create_user(
        user.username,
        user.password,
        user.role,
        subject_id=user.subject_id,
        hadm_id=user.hadm_id,
    )
    if result.get("error"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=result["error"])
    return result


@router.post("/login", response_model=AuthTokens)
async def login(user: UserLogin):
    if user.subject_id is not None and user.hadm_id is not None:
        requested_role = (user.role or "patient").strip().lower()
        if requested_role != "patient":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role for patient login")

        db_user = await authenticate_patient(user.subject_id, user.hadm_id)
    else:
        db_user = await authenticate_user(user.username, user.password)

    if not db_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    return await _create_session(
        db_user["username"],
        db_user["role"],
        subject_id=db_user.get("subject_id"),
        hadm_id=db_user.get("hadm_id"),
    )


@router.post("/refresh", response_model=AuthTokens)
async def refresh_tokens(body: TokenRefreshRequest):
    payload = decode_token(body.refresh_token)

    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    session_id = payload.get("sid")
    username = payload.get("sub")
    role = payload.get("role")
    subject_id = payload.get("subject_id")
    hadm_id = payload.get("hadm_id")
    refresh_jti = payload.get("jti")

    if not session_id or not username or not role or not refresh_jti:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token claims")

    session = await sessions_collection.find_one(
        {
            "session_id": session_id,
            "username": username,
            "revoked": {"$ne": True}
        }
    )

    if not session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session revoked")

    if session.get("refresh_jti") != refresh_jti:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token mismatch")

    refresh_hash = session.get("refresh_token_hash")
    if not refresh_hash or not verify_password(body.refresh_token, refresh_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token validation failed")

    user = await get_user_by_username(username)
    if not user:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is not active")
    if user.get("status", "active") == "disabled":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    new_access, new_refresh = _build_tokens(
        username,
        role,
        session_id,
        subject_id=subject_id,
        hadm_id=hadm_id,
    )
    new_access_payload = decode_token(new_access)
    new_refresh_payload = decode_token(new_refresh)

    await sessions_collection.update_one(
        {"session_id": session_id},
        {
            "$set": {
                "access_jti": new_access_payload.get("jti"),
                "refresh_jti": new_refresh_payload.get("jti"),
                "refresh_token_hash": hash_password(new_refresh),
                "updated_at": datetime.utcnow(),
                "expires_at": datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
            }
        }
    )

    return {
        "access_token": new_access,
        "refresh_token": new_refresh,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "role": role,
        "username": username,
        "subject_id": subject_id,
        "hadm_id": hadm_id,
    }


@router.post("/logout")
async def logout(user=Depends(get_current_user)):
    await sessions_collection.update_one(
        {"session_id": user["sid"]},
        {
            "$set": {
                "revoked": True,
                "revoked_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
            }
        }
    )
    return {"message": "Logged out successfully"}


@router.get("/me")
async def me(user=Depends(get_current_user)):
    # Patients have no DB record (auth via CSV)
    if user["role"] == "patient":
        return {
            "username": user["username"],
            "role": "patient",
            "subject_id": user.get("subject_id"),
            "hadm_id": user.get("hadm_id"),
            "approval_status": "approved",
        }

    # Clinicians have DB records
    account = await get_user_by_username(user["username"])
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")

    return {
        "username": account["username"],
        "role": account["role"],
        "subject_id": account.get("subject_id"),
        "hadm_id": account.get("hadm_id"),
        "approval_status": account.get("approval_status", "approved"),
    }


@router.get("/doctors")
async def get_available_doctors(user=Depends(require_role(["pharmacist", "admin"]))):
    """
    Get list of all available doctors for DDI escalation
    Returns list with doctor_id and username
    """
    doctors = await list_available_doctors()
    if doctors:
        return doctors

    return [
        {"doctor_id": "doctor1", "username": "doctor1"},
        {"doctor_id": "doctor2", "username": "doctor2"},
        {"doctor_id": "doctor3", "username": "doctor3"},
    ]


