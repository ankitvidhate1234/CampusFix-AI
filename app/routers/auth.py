"""Authentication, college onboarding, user registration, and profile routes."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import get_client_ip, get_current_user
from app.models import College, Department, User
from app.schemas import (
    CollegeRegisterRequest,
    LoginRequest,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    UserRegisterRequest,
)
from app.security import create_access_token, hash_password, verify_password
from app.services.audit_service import log_audit

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

DEFAULT_DEPARTMENTS = [
    ("Electrical & Power", "ELEC", "Lighting, fans, wiring, power backup, and sockets"),
    ("Plumbing & Water", "PLMB", "Water leakage, pipes, taps, washrooms, and drainage"),
    ("IT & Network", "ITNW", "Campus Wi-Fi, LAN, projectors, and classroom AV"),
    ("Civil & Furniture", "CIVL", "Desks, chairs, doors, windows, ceilings, and walls"),
    ("Housekeeping & Sanitation", "HSKP", "Cleanliness, waste disposal, and washroom hygiene"),
    ("Lab Equipment", "LABS", "Laboratory instruments, computers, and safety gear"),
    ("Campus Safety", "SAFE", "Fire safety, security lights, hazards, and emergency exits"),
    ("General Maintenance", "GENM", "General campus facility and hostel maintenance"),
]


def _serialize_user(user: User, college: College | None = None) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "college_id": user.college_id,
        "college_name": college.name if college else None,
        "college_code": college.code if college else None,
        "department_id": user.department_id,
        "phone": user.phone,
        "preferred_language": user.preferred_language,
        "is_active": user.is_active,
        "created_at": user.created_at,
    }


@router.post("/register-college", status_code=status.HTTP_201_CREATED)
def register_college(
    payload: CollegeRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Register a new independent college tenant along with its initial College Admin."""
    code_upper = payload.college_code.strip().upper()
    admin_email = payload.admin_email.strip().lower()

    if db.query(College).filter(College.code == code_upper).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"College code '{code_upper}' is already registered.",
        )

    if db.query(User).filter(User.email == admin_email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this admin email already exists.",
        )

    college = College(
        name=payload.college_name.strip(),
        code=code_upper,
        domain=payload.domain.strip() if payload.domain else None,
        address=payload.address.strip() if payload.address else None,
        city=payload.city.strip() if payload.city else None,
        state=payload.state.strip() if payload.state else None,
        contact_email=payload.contact_email.strip().lower(),
        contact_phone=payload.contact_phone.strip() if payload.contact_phone else None,
        status="active",
    )
    db.add(college)
    db.flush()

    for name, code, desc in DEFAULT_DEPARTMENTS:
        db.add(Department(college_id=college.id, name=name, code=code, description=desc))

    admin_user = User(
        college_id=college.id,
        full_name=payload.admin_name.strip(),
        email=admin_email,
        password_hash=hash_password(payload.admin_password),
        role="college_admin",
        phone=payload.admin_phone.strip() if payload.admin_phone else None,
        preferred_language="en",
        is_active=True,
    )
    db.add(admin_user)
    db.flush()

    log_audit(
        db,
        action="COLLEGE_REGISTERED",
        resource_type="college",
        resource_id=str(college.id),
        actor_id=admin_user.id,
        college_id=college.id,
        details={"college_code": college.code, "college_name": college.name},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(admin_user)
    db.refresh(college)

    token = create_access_token(admin_user.id, admin_user.role, college.id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(admin_user, college),
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(
    payload: UserRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Self-register a student or faculty member under an active registered college."""
    code_upper = payload.college_code.strip().upper()
    email = payload.email.strip().lower()

    college = db.query(College).filter(College.code == code_upper).first()
    if not college:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No college found with code '{code_upper}'.",
        )
    if college.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This college workspace is currently not accepting registrations.",
        )

    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email address is already registered.",
        )

    if payload.department_id is not None:
        dept = (
            db.query(Department)
            .filter(Department.id == payload.department_id, Department.college_id == college.id)
            .first()
        )
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected department does not belong to this college.",
            )

    user = User(
        college_id=college.id,
        department_id=payload.department_id,
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        phone=payload.phone.strip() if payload.phone else None,
        preferred_language=payload.preferred_language,
        is_active=True,
    )
    db.add(user)
    db.flush()

    log_audit(
        db,
        action="USER_SELF_REGISTERED",
        resource_type="user",
        resource_id=str(user.id),
        actor_id=user.id,
        college_id=college.id,
        details={"role": user.role, "email": user.email},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.role, user.college_id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(user, college),
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Authenticate a user of any role and return a JWT access token."""
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Contact your college administrator.",
        )

    college = None
    if user.college_id is not None:
        college = db.query(College).filter(College.id == user.college_id).first()
        if not college or college.status != "active":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="College workspace is suspended or pending approval.",
            )

    log_audit(
        db,
        action="USER_LOGIN",
        resource_type="user",
        resource_id=str(user.id),
        actor_id=user.id,
        college_id=user.college_id,
        details={"role": user.role},
        ip_address=get_client_ip(request),
    )
    db.commit()

    token = create_access_token(user.id, user.role, user.college_id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(user, college),
    }


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    college = (
        db.query(College).filter(College.id == current_user.college_id).first()
        if current_user.college_id
        else None
    )
    return _serialize_user(current_user, college)


@router.patch("/me")
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone.strip() or None
    if payload.preferred_language is not None:
        current_user.preferred_language = payload.preferred_language
    if payload.department_id is not None and current_user.college_id is not None:
        dept = (
            db.query(Department)
            .filter(
                Department.id == payload.department_id,
                Department.college_id == current_user.college_id,
            )
            .first()
        )
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Department does not belong to your college.",
            )
        current_user.department_id = payload.department_id

    db.commit()
    db.refresh(current_user)
    college = (
        db.query(College).filter(College.id == current_user.college_id).first()
        if current_user.college_id
        else None
    )
    return _serialize_user(current_user, college)


@router.post("/change-password")
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    current_user.password_hash = hash_password(payload.new_password)
    log_audit(
        db,
        action="PASSWORD_CHANGED",
        resource_type="user",
        resource_id=str(current_user.id),
        actor_id=current_user.id,
        college_id=current_user.college_id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Password updated successfully."}
