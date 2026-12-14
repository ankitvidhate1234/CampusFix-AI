"""FastAPI dependencies for authentication, RBAC, and strict college tenant isolation."""

from typing import Callable, Iterable
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import College, User
from app.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)

VALID_ROLES = {"student", "faculty", "college_admin", "maintenance", "super_admin"}
COLLEGE_SCOPED_ROLES = {"student", "faculty", "college_admin", "maintenance"}


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate Bearer JWT and load active user from database."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required.",
        )

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload.get("sub", 0))
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )

    if user.role in COLLEGE_SCOPED_ROLES:
        if user.college_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="College-scoped user must belong to a registered college.",
            )
        college = db.query(College).filter(College.id == user.college_id).first()
        if not college or college.status != "active":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="College workspace is suspended or pending approval.",
            )

    return user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Dependency factory enforcing role-based access control."""
    allowed_set = set(allowed_roles)

    def _role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action.",
            )
        return current_user

    return _role_checker


def assert_same_college(user: User, target_college_id: int) -> None:
    """Enforce strict multi-tenant boundary on college-owned resources."""
    if user.role == "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super Admin cannot access private college operational records.",
        )
    if user.college_id != target_college_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: resource belongs to a different college.",
        )


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
