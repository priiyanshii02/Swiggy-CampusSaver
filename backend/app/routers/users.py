
from fastapi import APIRouter, Depends
from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.user import UserResponse

router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


@router.get("/me", response_model=UserResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return current_user

@router.get("/admin-check")
def admin_check(
    current_user: User = Depends(
        require_role(UserRole.ADMIN)
    )
):
    return {
        "message": "Welcome Admin!",
        "user": current_user.full_name,
        "role": current_user.role
    }


@router.get("/student-dashboard")
def student_dashboard(
    current_user: User = Depends(
        require_role(UserRole.STUDENT)
    )
):
    return {
        "message": "Welcome to Student Dashboard!",
        "user": current_user.full_name,
        "role": current_user.role
    }



@router.get("/restaurant-dashboard")
def restaurant_dashboard(
    current_user: User = Depends(
        require_role(UserRole.RESTAURANT_PARTNER)
    )
):
    return {
        "message": "Welcome to Restaurant Partner Dashboard!",
        "user": current_user.full_name,
        "role": current_user.role
    }



@router.get("/event-dashboard")
def event_dashboard(
    current_user: User = Depends(
        require_role(UserRole.EVENT_ORGANIZER)
    )
):
    return {
        "message": "Welcome to Event Organizer Dashboard!",
        "user": current_user.full_name,
        "role": current_user.role
    }
