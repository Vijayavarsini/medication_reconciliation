from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.app.auth.dependencies import require_role
from backend.app.schemas.admin import (
    AdminOverviewResponse,
    AdminAuditEntry,
    UserCreateRequest,
    UserListResponse,
    UserUpdateRequest,
    UserStatusUpdateRequest,
)
from backend.app.services.admin_service import (
    get_admin_overview,
    list_users,
    create_user_admin,
    update_user_admin,
    update_user_status,
)
from backend.app.services.audit_service import audit_service

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/overview", response_model=AdminOverviewResponse)
async def admin_overview(user=Depends(require_role(["admin"]))):
    return await get_admin_overview()


@router.get("/users", response_model=UserListResponse)
async def get_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = None,
    role: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    user=Depends(require_role(["admin"])),
):
    return await list_users(
        page=page,
        page_size=page_size,
        search=search,
        role=role,
        status=status_filter,
    )


@router.post("/users", response_model=dict)
async def create_user(
    payload: UserCreateRequest,
    user=Depends(require_role(["admin"])),
):
    result = await create_user_admin(
        username=payload.username,
        password=payload.password,
        role=payload.role,
        status=payload.status,
    )

    if result.get("error"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=result["error"])

    await audit_service.log_event(
        subject_id=0,
        hadm_id=0,
        event_type="ADMIN_USER_CREATED",
        event_data={
            "username": payload.username,
            "role": payload.role,
            "status": payload.status,
            "created_by": user.get("username"),
        },
        clinician_id=user.get("username"),
        action_taken="create_user",
    )

    return result


@router.patch("/users/{username}", response_model=dict)
async def update_user(
    username: str,
    payload: UserUpdateRequest,
    user=Depends(require_role(["admin"])),
):
    result = await update_user_admin(username, role=payload.role)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    await audit_service.log_event(
        subject_id=0,
        hadm_id=0,
        event_type="ADMIN_USER_UPDATED",
        event_data={
            "username": username,
            "role": payload.role,
            "updated_by": user.get("username"),
        },
        clinician_id=user.get("username"),
        action_taken="update_user",
    )

    return result


@router.patch("/users/{username}/status", response_model=dict)
async def update_user_status_route(
    username: str,
    payload: UserStatusUpdateRequest,
    user=Depends(require_role(["admin"])),
):
    result = await update_user_status(username, payload.status, user.get("username"))
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    await audit_service.log_event(
        subject_id=0,
        hadm_id=0,
        event_type="ADMIN_USER_STATUS_UPDATED",
        event_data={
            "username": username,
            "status": payload.status,
            "updated_by": user.get("username"),
        },
        clinician_id=user.get("username"),
        action_taken="update_user_status",
    )

    return result


@router.get("/audit-logs", response_model=list[AdminAuditEntry])
async def get_audit_logs(
    limit: int = Query(5, ge=1, le=50),
    user=Depends(require_role(["admin"])),
):
    return audit_service.get_recent_events(limit)
