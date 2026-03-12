from fastapi import APIRouter, Depends, Request

from src.dependencies import get_current_user
from src.services import audit_service

router = APIRouter(tags=["auth"])


@router.post("/logout")
async def logout(request: Request, user: dict = Depends(get_current_user)):
    await audit_service.write(
        user_id=user["sub"],
        user_email=user.get("email", ""),
        event_type="LOGOUT",
        request=request,
        object_type="user",
        object_id=user["sub"],
    )
    return {"status": "logged_out"}
