"""College workspace configuration, tenant user/structure management, and Super Admin controls."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import get_client_ip, get_current_user, require_roles
from app.models import AuditLog, Building, College, Complaint, Department, Location, User
from app.schemas import (
    AdminCreateUserRequest,
    BuildingCreate,
    CollegeUpdateRequest,
    DepartmentCreate,
    LocationCreate,
    SuperAdminCollegeStatusRequest,
    UserAdminUpdateRequest,
)
from app.security import hash_password
from app.services.audit_service import log_audit

router = APIRouter(tags=["Colleges & Administration"])


@router.get("/api/colleges/public")
def list_public_colleges(db: Session = Depends(get_db)):
    """Public directory of active colleges (code & name only) for onboarding/registration."""
    colleges = (
        db.query(College)
        .filter(College.status == "active")
        .order_by(College.name.asc())
        .all()
    )
    return [
        {"id": c.id, "name": c.name, "code": c.code, "city": c.city, "state": c.state}
        for c in colleges
    ]


@router.get("/api/colleges/lookup/{college_code}")
def lookup_college_by_code(college_code: str, db: Session = Depends(get_db)):
    """Return active college metadata and department options for registration."""
    college = (
        db.query(College)
        .filter(College.code == college_code.strip().upper(), College.status == "active")
        .first()
    )
    if not college:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active college not found.")
    departments = (
        db.query(Department)
        .filter(Department.college_id == college.id)
        .order_by(Department.name.asc())
        .all()
    )
    return {
        "id": college.id,
        "name": college.name,
        "code": college.code,
        "departments": [{"id": d.id, "name": d.name, "code": d.code} for d in departments],
    }


@router.get("/api/college/me")
def get_my_college(
    current_user: User = Depends(require_roles("student", "faculty", "college_admin", "maintenance")),
    db: Session = Depends(get_db),
):
    college = db.query(College).filter(College.id == current_user.college_id).first()
    if not college:
        raise HTTPException(status_code=404, detail="College not found.")
    return {
        "id": college.id,
        "name": college.name,
        "code": college.code,
        "domain": college.domain,
        "address": college.address,
        "city": college.city,
        "state": college.state,
        "contact_email": college.contact_email,
        "contact_phone": college.contact_phone,
        "status": college.status,
        "created_at": college.created_at,
    }


@router.patch("/api/college/me")
def update_my_college(
    payload: CollegeUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    college = db.query(College).filter(College.id == current_user.college_id).first()
    if not college:
        raise HTTPException(status_code=404, detail="College not found.")

    for field in ("name", "domain", "address", "city", "state", "contact_email", "contact_phone"):
        val = getattr(payload, field)
        if val is not None:
            setattr(college, field, val.strip() if isinstance(val, str) else val)

    log_audit(
        db,
        action="COLLEGE_UPDATED",
        resource_type="college",
        resource_id=str(college.id),
        actor_id=current_user.id,
        college_id=college.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(college)
    return {"message": "College settings updated.", "college": {"id": college.id, "name": college.name, "code": college.code}}


# --- Departments (strictly scoped to current_user.college_id) ---

@router.get("/api/college/departments")
def list_departments(
    current_user: User = Depends(require_roles("student", "faculty", "college_admin", "maintenance")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Department)
        .filter(Department.college_id == current_user.college_id)
        .order_by(Department.name.asc())
        .all()
    )
    return [{"id": d.id, "name": d.name, "code": d.code, "description": d.description} for d in rows]


@router.post("/api/college/departments", status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    request: Request,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Department)
        .filter(
            Department.college_id == current_user.college_id,
            func.lower(Department.name) == payload.name.strip().lower(),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Department already exists in your college.")

    dept = Department(
        college_id=current_user.college_id,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        description=payload.description.strip() if payload.description else None,
    )
    db.add(dept)
    db.flush()
    log_audit(
        db,
        action="DEPARTMENT_CREATED",
        resource_type="department",
        resource_id=str(dept.id),
        actor_id=current_user.id,
        college_id=current_user.college_id,
        details={"name": dept.name},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(dept)
    return {"id": dept.id, "name": dept.name, "code": dept.code, "description": dept.description}


@router.delete("/api/college/departments/{dept_id}")
def delete_department(
    dept_id: int,
    request: Request,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    dept = (
        db.query(Department)
        .filter(Department.id == dept_id, Department.college_id == current_user.college_id)
        .first()
    )
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found in your college.")
    db.delete(dept)
    log_audit(
        db,
        action="DEPARTMENT_DELETED",
        resource_type="department",
        resource_id=str(dept_id),
        actor_id=current_user.id,
        college_id=current_user.college_id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Department deleted."}


# --- Buildings & Locations (strictly scoped to current_user.college_id) ---

@router.get("/api/college/buildings")
def list_buildings(
    current_user: User = Depends(require_roles("student", "faculty", "college_admin", "maintenance")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Building)
        .filter(Building.college_id == current_user.college_id)
        .order_by(Building.name.asc())
        .all()
    )
    return [
        {"id": b.id, "name": b.name, "code": b.code, "floors_count": b.floors_count}
        for b in rows
    ]


@router.post("/api/college/buildings", status_code=status.HTTP_201_CREATED)
def create_building(
    payload: BuildingCreate,
    request: Request,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Building)
        .filter(
            Building.college_id == current_user.college_id,
            func.lower(Building.name) == payload.name.strip().lower(),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Building already exists in your college.")

    bld = Building(
        college_id=current_user.college_id,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        floors_count=payload.floors_count,
    )
    db.add(bld)
    db.flush()
    log_audit(
        db,
        action="BUILDING_CREATED",
        resource_type="building",
        resource_id=str(bld.id),
        actor_id=current_user.id,
        college_id=current_user.college_id,
        details={"name": bld.name},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(bld)
    return {"id": bld.id, "name": bld.name, "code": bld.code, "floors_count": bld.floors_count}


@router.delete("/api/college/buildings/{building_id}")
def delete_building(
    building_id: int,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    bld = (
        db.query(Building)
        .filter(Building.id == building_id, Building.college_id == current_user.college_id)
        .first()
    )
    if not bld:
        raise HTTPException(status_code=404, detail="Building not found in your college.")
    db.delete(bld)
    db.commit()
    return {"message": "Building deleted."}


@router.get("/api/college/locations")
def list_locations(
    building_id: int | None = None,
    current_user: User = Depends(require_roles("student", "faculty", "college_admin", "maintenance")),
    db: Session = Depends(get_db),
):
    q = db.query(Location).filter(Location.college_id == current_user.college_id)
    if building_id is not None:
        q = q.filter(Location.building_id == building_id)
    rows = q.order_by(Location.building_id.asc(), Location.floor.asc(), Location.room_number.asc()).all()
    buildings_map = {
        b.id: b.name
        for b in db.query(Building).filter(Building.college_id == current_user.college_id).all()
    }
    return [
        {
            "id": loc.id,
            "building_id": loc.building_id,
            "building_name": buildings_map.get(loc.building_id, ""),
            "floor": loc.floor,
            "room_number": loc.room_number,
            "room_type": loc.room_type,
        }
        for loc in rows
    ]


@router.post("/api/college/locations", status_code=status.HTTP_201_CREATED)
def create_location(
    payload: LocationCreate,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    bld = (
        db.query(Building)
        .filter(Building.id == payload.building_id, Building.college_id == current_user.college_id)
        .first()
    )
    if not bld:
        raise HTTPException(status_code=404, detail="Building not found in your college.")

    loc = Location(
        college_id=current_user.college_id,
        building_id=bld.id,
        floor=payload.floor.strip(),
        room_number=payload.room_number.strip(),
        room_type=payload.room_type.strip(),
    )
    db.add(loc)
    db.commit()
    db.refresh(loc)
    return {
        "id": loc.id,
        "building_id": loc.building_id,
        "building_name": bld.name,
        "floor": loc.floor,
        "room_number": loc.room_number,
        "room_type": loc.room_type,
    }


@router.delete("/api/college/locations/{location_id}")
def delete_location(
    location_id: int,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    loc = (
        db.query(Location)
        .filter(Location.id == location_id, Location.college_id == current_user.college_id)
        .first()
    )
    if not loc:
        raise HTTPException(status_code=404, detail="Location not found in your college.")
    db.delete(loc)
    db.commit()
    return {"message": "Location deleted."}


# --- College User Management (strictly scoped to current_user.college_id) ---

@router.get("/api/college/users")
def list_college_users(
    role: str | None = None,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    q = db.query(User).filter(User.college_id == current_user.college_id)
    if role:
        q = q.filter(User.role == role)
    users = q.order_by(User.created_at.desc()).all()
    dept_map = {
        d.id: d.name
        for d in db.query(Department).filter(Department.college_id == current_user.college_id).all()
    }
    return [
        {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "role": u.role,
            "department_id": u.department_id,
            "department_name": dept_map.get(u.department_id) if u.department_id else None,
            "phone": u.phone,
            "preferred_language": u.preferred_language,
            "is_active": u.is_active,
            "created_at": u.created_at,
        }
        for u in users
    ]


@router.get("/api/college/maintenance-staff")
def list_maintenance_staff(
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    staff = (
        db.query(User)
        .filter(
            User.college_id == current_user.college_id,
            User.role == "maintenance",
            User.is_active.is_(True),
        )
        .order_by(User.full_name.asc())
        .all()
    )
    dept_map = {
        d.id: d.name
        for d in db.query(Department).filter(Department.college_id == current_user.college_id).all()
    }
    return [
        {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "department_id": u.department_id,
            "department_name": dept_map.get(u.department_id) if u.department_id else None,
        }
        for u in staff
    ]


@router.post("/api/college/users", status_code=status.HTTP_201_CREATED)
def admin_create_user(
    payload: AdminCreateUserRequest,
    request: Request,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="Email is already registered.")

    if payload.department_id is not None:
        dept = (
            db.query(Department)
            .filter(Department.id == payload.department_id, Department.college_id == current_user.college_id)
            .first()
        )
        if not dept:
            raise HTTPException(status_code=400, detail="Department does not belong to your college.")

    new_user = User(
        college_id=current_user.college_id,
        department_id=payload.department_id,
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        phone=payload.phone.strip() if payload.phone else None,
        preferred_language=payload.preferred_language,
        is_active=True,
    )
    db.add(new_user)
    db.flush()
    log_audit(
        db,
        action="COLLEGE_USER_CREATED",
        resource_type="user",
        resource_id=str(new_user.id),
        actor_id=current_user.id,
        college_id=current_user.college_id,
        details={"role": new_user.role, "email": new_user.email},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(new_user)
    return {
        "id": new_user.id,
        "full_name": new_user.full_name,
        "email": new_user.email,
        "role": new_user.role,
        "department_id": new_user.department_id,
        "is_active": new_user.is_active,
    }


@router.patch("/api/college/users/{user_id}")
def admin_update_user(
    user_id: int,
    payload: UserAdminUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    target = (
        db.query(User)
        .filter(User.id == user_id, User.college_id == current_user.college_id)
        .first()
    )
    if not target:
        raise HTTPException(status_code=404, detail="User not found in your college.")

    if target.id == current_user.id and payload.is_active is False:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own admin account.")

    if payload.role is not None:
        target.role = payload.role
    if payload.department_id is not None:
        dept = (
            db.query(Department)
            .filter(Department.id == payload.department_id, Department.college_id == current_user.college_id)
            .first()
        )
        if not dept:
            raise HTTPException(status_code=400, detail="Department does not belong to your college.")
        target.department_id = payload.department_id
    if payload.is_active is not None:
        target.is_active = payload.is_active

    log_audit(
        db,
        action="COLLEGE_USER_UPDATED",
        resource_type="user",
        resource_id=str(target.id),
        actor_id=current_user.id,
        college_id=current_user.college_id,
        details=payload.model_dump(exclude_none=True),
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "User updated.", "id": target.id, "role": target.role, "is_active": target.is_active}


@router.get("/api/college/audit-logs")
def college_audit_logs(
    limit: int = 50,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.college_id == current_user.college_id)
        .order_by(AuditLog.created_at.desc())
        .limit(min(limit, 200))
        .all()
    )
    return [
        {
            "id": l.id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "actor_id": l.actor_id,
            "details": l.details,
            "created_at": l.created_at,
        }
        for l in logs
    ]


# --- Platform Super Admin Routes (no private complaint content exposed) ---

@router.get("/api/super-admin/overview")
def super_admin_overview(
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    total_colleges = db.query(func.count(College.id)).scalar() or 0
    active_colleges = db.query(func.count(College.id)).filter(College.status == "active").scalar() or 0
    pending_colleges = db.query(func.count(College.id)).filter(College.status == "pending").scalar() or 0
    suspended_colleges = db.query(func.count(College.id)).filter(College.status == "suspended").scalar() or 0
    total_users = db.query(func.count(User.id)).scalar() or 0
    total_complaints = db.query(func.count(Complaint.id)).scalar() or 0
    resolved_complaints = (
        db.query(func.count(Complaint.id))
        .filter(Complaint.status.in_(["Resolved", "Closed"]))
        .scalar()
        or 0
    )
    return {
        "total_colleges": total_colleges,
        "active_colleges": active_colleges,
        "pending_colleges": pending_colleges,
        "suspended_colleges": suspended_colleges,
        "total_users": total_users,
        "total_complaints_count": total_complaints,
        "resolved_complaints_count": resolved_complaints,
    }


@router.get("/api/super-admin/colleges")
def super_admin_list_colleges(
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    colleges = db.query(College).order_by(College.created_at.desc()).all()
    user_counts = dict(
        db.query(User.college_id, func.count(User.id))
        .filter(User.college_id.isnot(None))
        .group_by(User.college_id)
        .all()
    )
    complaint_counts = dict(
        db.query(Complaint.college_id, func.count(Complaint.id))
        .group_by(Complaint.college_id)
        .all()
    )
    return [
        {
            "id": c.id,
            "name": c.name,
            "code": c.code,
            "city": c.city,
            "state": c.state,
            "contact_email": c.contact_email,
            "status": c.status,
            "users_count": user_counts.get(c.id, 0),
            "complaints_count": complaint_counts.get(c.id, 0),
            "created_at": c.created_at,
        }
        for c in colleges
    ]


@router.patch("/api/super-admin/colleges/{college_id}/status")
def super_admin_update_college_status(
    college_id: int,
    payload: SuperAdminCollegeStatusRequest,
    request: Request,
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    college = db.query(College).filter(College.id == college_id).first()
    if not college:
        raise HTTPException(status_code=404, detail="College not found.")

    old_status = college.status
    college.status = payload.status
    log_audit(
        db,
        action="SUPER_ADMIN_COLLEGE_STATUS_CHANGED",
        resource_type="college",
        resource_id=str(college.id),
        actor_id=current_user.id,
        college_id=college.id,
        details={"from": old_status, "to": payload.status, "reason": payload.reason},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": f"College {college.code} status updated to {payload.status}.", "status": college.status}


@router.get("/api/super-admin/audit-logs")
def super_admin_audit_logs(
    limit: int = 50,
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AuditLog)
        .order_by(AuditLog.created_at.desc())
        .limit(min(limit, 200))
        .all()
    )
    return [
        {
            "id": l.id,
            "college_id": l.college_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "created_at": l.created_at,
        }
        for l in logs
    ]
