from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from backend.app.auth.jwt_handler import decode_token
from backend.app.db.database import sessions_collection
from backend.app.auth.user_service import get_user_by_username
from datetime import datetime

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required"
        )

    token = credentials.credentials
    payload = decode_token(token)

    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type"
        )

    username = payload.get("sub")
    role = payload.get("role")
    session_id = payload.get("sid")
    token_jti = payload.get("jti")
    token_subject_id = payload.get("subject_id")
    token_hadm_id = payload.get("hadm_id")

    if not username or not role or not session_id or not token_jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token claims"
        )

    # Patients authenticate via admissions.csv (no DB record), clinicians do have DB records
    if role == "patient":
        # Patient validation: check token claims directly (no DB lookup)
        if token_subject_id is None or token_hadm_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Patient token missing identity claims"
            )
        user = None  # Patients have no DB record
    else:
        # Clinician validation: check DB record exists
        user = await get_user_by_username(username)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Account not found"
            )
        if user.get("status", "active") == "disabled":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account disabled"
            )

    session = await sessions_collection.find_one(
        {
            "session_id": session_id,
            "username": username,
            "revoked": {"$ne": True}
        }
    )

    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is invalid or revoked"
        )

    if session.get("expires_at") and session["expires_at"] < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired"
        )

    if session.get("access_jti") != token_jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session token mismatch"
        )

    # Return validated user context
    return {
        "username": username,
        "user_id": username,
        "role": role,
        "sid": session_id,
        "jti": token_jti,
        "subject_id": token_subject_id if role == "patient" else (user.get("subject_id") if user else None),
        "hadm_id": token_hadm_id if role == "patient" else (user.get("hadm_id") if user else None),
    }

def require_role(allowed_roles: list):
    async def role_checker(user=Depends(get_current_user)):
        if user.get("role") not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient privileges"
            )
        return user

    return role_checker