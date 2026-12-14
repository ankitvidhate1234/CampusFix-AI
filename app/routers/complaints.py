"""Complaint submission, tracking, assignment, maintenance workflow, and feedback routes."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from app.config import get_settings
from app.database import get_db
from app.dependencies import assert_same_college, get_client_ip, require_roles
from app.models import (
    Assignment,
    Building,
    College,
    Complaint,
    ComplaintImage,
    Department,
    Feedback,
    Location,
    StatusHistory,
    User,
)
from app.schemas import (
    AdminReviewRequest,
    AssignComplaintRequest,
    ComplaintCreate,
    EscalateComplaintRequest,
    FeedbackCreate,
    LinkDuplicateRequest,
    MaintenanceActionRequest,
    VerifyResolutionRequest,
)
from app.services.ai_service import analyze_complaint_text, find_duplicate_candidates
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification, notify_college_admins
from app.services.storage_service import save_complaint_image

router = APIRouter(prefix="/api/complaints", tags=["Complaints"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_complaint_access(db: Session, user: User, complaint: Complaint) -> None:
    assert_same_college(user, complaint.college_id)
    if user.role == "college_admin":
        return
    if user.role == "student" and complaint.reporter_id == user.id:
        return
    if user.role == "faculty":
        if complaint.reporter_id == user.id or (
            user.department_id is not None and complaint.department_id == user.department_id
        ):
            return
    if user.role == "maintenance":
        assigned = (
            db.query(Assignment)
            .filter(
                Assignment.complaint_id == complaint.id,
                Assignment.assigned_to_id == user.id,
            )
            .first()
        )
        if assigned:
            return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this complaint.",
    )


def _serialize_complaint_summary(c: Complaint, db: Session) -> dict:
    dept_name = c.department.name if c.department else None
    bld_name = c.building.name if c.building else None
    reporter_name = c.reporter.full_name if c.reporter else None
    active_assignment = (
        db.query(Assignment)
        .filter(Assignment.complaint_id == c.id)
        .order_by(Assignment.created_at.desc())
        .first()
    )
    return {
        "id": c.id,
        "tracking_id": c.tracking_id,
        "college_id": c.college_id,
        "title": c.title,
        "description": c.description,
        "language": c.language,
        "normalized_description": c.normalized_description,
        "category": c.category,
        "priority": c.priority,
        "status": c.status,
        "location_text": c.location_text,
        "department_id": c.department_id,
        "department_name": dept_name,
        "building_id": c.building_id,
        "building_name": bld_name,
        "reporter_id": c.reporter_id,
        "reporter_name": reporter_name,
        "ai_suggested_category": c.ai_suggested_category,
        "ai_suggested_department": c.ai_suggested_department,
        "ai_suggested_priority": c.ai_suggested_priority,
        "ai_mode": c.ai_mode,
        "ai_reviewed": c.ai_reviewed,
        "needs_human_safety_review": c.needs_human_safety_review,
        "escalated": c.escalated,
        "duplicate_of_id": c.duplicate_of_id,
        "assigned_to_id": active_assignment.assigned_to_id if active_assignment else None,
        "assigned_to_name": active_assignment.assigned_to.full_name if active_assignment and active_assignment.assigned_to else None,
        "assignment_status": active_assignment.status if active_assignment else None,
        "created_at": c.created_at,
        "updated_at": c.updated_at,
        "resolved_at": c.resolved_at,
        "closed_at": c.closed_at,
    }


def _serialize_complaint_detail(c: Complaint, db: Session) -> dict:
    base = _serialize_complaint_summary(c, db)
    keywords = []
    duplicates = []
    try:
        keywords = json.loads(c.ai_keywords) if c.ai_keywords else []
    except json.JSONDecodeError:
        keywords = []
    try:
        duplicates = json.loads(c.suggested_duplicate_ids) if c.suggested_duplicate_ids else []
    except json.JSONDecodeError:
        duplicates = []

    images = [
        {
            "id": img.id,
            "image_type": img.image_type,
            "file_name": img.file_name,
            "content_type": img.content_type,
            "url": f"/api/complaints/images/{img.id}",
            "created_at": img.created_at,
        }
        for img in sorted(c.images, key=lambda x: x.created_at)
    ]

    assignments = [
        {
            "id": a.id,
            "assigned_to_id": a.assigned_to_id,
            "assigned_to_name": a.assigned_to.full_name if a.assigned_to else None,
            "assigned_by_name": a.assigned_by.full_name if a.assigned_by else None,
            "status": a.status,
            "rejection_reason": a.rejection_reason,
            "work_notes": a.work_notes,
            "accepted_at": a.accepted_at,
            "completed_at": a.completed_at,
            "created_at": a.created_at,
        }
        for a in sorted(c.assignments, key=lambda x: x.created_at, reverse=True)
    ]

    history = [
        {
            "id": h.id,
            "from_status": h.from_status,
            "to_status": h.to_status,
            "note": h.note,
            "changed_by_name": h.changed_by.full_name if h.changed_by else None,
            "changed_by_role": h.changed_by.role if h.changed_by else None,
            "created_at": h.created_at,
        }
        for h in sorted(c.status_history, key=lambda x: x.created_at)
    ]

    feedback = None
    if c.feedback:
        feedback = {
            "id": c.feedback.id,
            "rating": c.feedback.rating,
            "comment": c.feedback.comment,
            "created_at": c.feedback.created_at,
        }

    base.update(
        {
            "ai_keywords": keywords,
            "ai_summary": c.ai_summary,
            "ai_confidence_note": c.ai_confidence_note,
            "suggested_duplicates": duplicates,
            "escalation_reason": c.escalation_reason,
            "rejection_reason": c.rejection_reason,
            "images": images,
            "assignments": assignments,
            "status_history": history,
            "feedback": feedback,
        }
    )
    return base


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_complaint(
    payload: ComplaintCreate,
    request: Request,
    current_user: User = Depends(require_roles("student", "faculty", "college_admin")),
    db: Session = Depends(get_db),
):
    """Submit a new complaint, run AI triage + duplicate scan, and issue a unique tracking ID."""
    college = db.query(College).filter(College.id == current_user.college_id).first()
    if not college:
        raise HTTPException(status_code=404, detail="College not found.")

    dept_id = payload.department_id
    if dept_id is not None:
        dept = (
            db.query(Department)
            .filter(Department.id == dept_id, Department.college_id == current_user.college_id)
            .first()
        )
        if not dept:
            raise HTTPException(status_code=400, detail="Department does not belong to your college.")

    building = None
    if payload.building_id is not None:
        building = (
            db.query(Building)
            .filter(Building.id == payload.building_id, Building.college_id == current_user.college_id)
            .first()
        )
        if not building:
            raise HTTPException(status_code=400, detail="Building does not belong to your college.")

    location = None
    if payload.location_id is not None:
        location = (
            db.query(Location)
            .filter(Location.id == payload.location_id, Location.college_id == current_user.college_id)
            .first()
        )
        if not location:
            raise HTTPException(status_code=400, detail="Location does not belong to your college.")
        if building is None:
            building = db.query(Building).filter(Building.id == location.building_id).first()

    loc_parts = []
    if building:
        loc_parts.append(building.name)
    if location:
        loc_parts.append(f"{location.floor} - {location.room_type} {location.room_number}")
    if payload.location_text:
        loc_parts.append(payload.location_text.strip())
    location_text = " | ".join(dict.fromkeys(p for p in loc_parts if p)) or "Campus General"

    college_depts = db.query(Department).filter(Department.college_id == current_user.college_id).all()
    dept_names = [d.name for d in college_depts]

    ai_result = analyze_complaint_text(
        title=payload.title,
        description=payload.description,
        location_text=location_text,
        language=payload.language,
        available_departments=dept_names,
    )

    duplicates = find_duplicate_candidates(
        db,
        college_id=current_user.college_id,
        title=payload.title,
        description=payload.description,
        location_text=location_text,
    )

    if dept_id is None:
        matched_dept = next(
            (d for d in college_depts if d.name.lower() == ai_result["suggested_department"].lower()),
            None,
        )
        if matched_dept:
            dept_id = matched_dept.id

    count_in_college = (
        db.query(func.count(Complaint.id))
        .filter(Complaint.college_id == current_user.college_id)
        .scalar()
        or 0
    )
    tracking_id = f"CMP-{college.code}-{count_in_college + 1:04d}"
    while db.query(Complaint).filter(Complaint.tracking_id == tracking_id).first():
        count_in_college += 1
        tracking_id = f"CMP-{college.code}-{count_in_college + 1:04d}"

    complaint = Complaint(
        tracking_id=tracking_id,
        college_id=current_user.college_id,
        reporter_id=current_user.id,
        department_id=dept_id,
        building_id=building.id if building else None,
        location_id=location.id if location else None,
        location_text=location_text,
        title=payload.title.strip(),
        description=payload.description.strip(),
        language=ai_result["detected_language"],
        normalized_description=ai_result["normalized_description"],
        category=payload.category.strip() if payload.category else ai_result["suggested_category"],
        priority=ai_result["suggested_priority"],
        status="Submitted",
        ai_suggested_category=ai_result["suggested_category"],
        ai_suggested_department=ai_result["suggested_department"],
        ai_suggested_priority=ai_result["suggested_priority"],
        ai_keywords=json.dumps(ai_result["keywords"]),
        ai_summary=ai_result["summary"],
        ai_confidence_note=ai_result["confidence_note"],
        ai_mode=ai_result["ai_mode"],
        needs_human_safety_review=ai_result["needs_human_safety_review"],
        suggested_duplicate_ids=json.dumps(duplicates),
    )
    db.add(complaint)
    db.flush()

    db.add(
        StatusHistory(
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            changed_by_id=current_user.id,
            from_status=None,
            to_status="Submitted",
            note="Complaint submitted and analyzed by AI triage.",
        )
    )

    create_notification(
        db,
        user_id=current_user.id,
        college_id=current_user.college_id,
        complaint_id=complaint.id,
        event_type="complaint_submitted",
        title=f"Complaint Registered: {complaint.tracking_id}",
        message=f"Your complaint '{complaint.title}' has been logged with status Submitted.",
    )

    if complaint.needs_human_safety_review:
        notify_college_admins(
            db,
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            event_type="critical_safety_escalation",
            title=f"URGENT Safety Review: {complaint.tracking_id}",
            message=f"AI flagged a potential safety hazard at {complaint.location_text}. Immediate human verification required.",
        )
    else:
        notify_college_admins(
            db,
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            event_type="new_complaint",
            title=f"New Complaint: {complaint.tracking_id}",
            message=f"{current_user.full_name} reported '{complaint.title}' ({complaint.category}).",
        )

    log_audit(
        db,
        action="COMPLAINT_SUBMITTED",
        resource_type="complaint",
        resource_id=str(complaint.id),
        actor_id=current_user.id,
        college_id=current_user.college_id,
        details={"tracking_id": complaint.tracking_id, "priority": complaint.priority},
        ip_address=get_client_ip(request),
    )

    db.commit()
    db.refresh(complaint)
    return _serialize_complaint_detail(complaint, db)


@router.get("")
def list_complaints(
    status_filter: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    scope: Optional[str] = None,
    current_user: User = Depends(require_roles("student", "faculty", "college_admin", "maintenance")),
    db: Session = Depends(get_db),
):
    """List complaints strictly within current_user.college_id and role permissions."""
    q = db.query(Complaint).filter(Complaint.college_id == current_user.college_id)

    if current_user.role == "student":
        q = q.filter(Complaint.reporter_id == current_user.id)
    elif current_user.role == "faculty":
        if scope == "mine" or current_user.department_id is None:
            q = q.filter(Complaint.reporter_id == current_user.id)
        elif scope == "department":
            q = q.filter(Complaint.department_id == current_user.department_id)
        else:
            q = q.filter(
                or_(
                    Complaint.reporter_id == current_user.id,
                    Complaint.department_id == current_user.department_id,
                )
            )
    elif current_user.role == "maintenance":
        assigned_ids = (
            db.query(Assignment.complaint_id)
            .filter(
                Assignment.college_id == current_user.college_id,
                Assignment.assigned_to_id == current_user.id,
            )
        )
        q = q.filter(Complaint.id.in_(assigned_ids))

    if status_filter:
        q = q.filter(Complaint.status == status_filter)
    if priority:
        q = q.filter(Complaint.priority == priority)
    if category:
        q = q.filter(Complaint.category == category)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Complaint.tracking_id.ilike(term),
                Complaint.title.ilike(term),
                Complaint.description.ilike(term),
                Complaint.location_text.ilike(term),
            )
        )

    rows = q.order_by(Complaint.created_at.desc()).all()
    return [_serialize_complaint_summary(c, db) for c in rows]


@router.get("/track/{tracking_id}")
def track_complaint_by_code(
    tracking_id: str,
    current_user: User = Depends(require_roles("student", "faculty", "college_admin", "maintenance")),
    db: Session = Depends(get_db),
):
    complaint = (
        db.query(Complaint)
        .filter(
            Complaint.tracking_id == tracking_id.strip().upper(),
            Complaint.college_id == current_user.college_id,
        )
        .first()
    )
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint tracking ID not found in your college.")
    _ensure_complaint_access(db, current_user, complaint)
    return _serialize_complaint_detail(complaint, db)


@router.get("/images/{image_id}")
def download_complaint_image(
    image_id: int,
    current_user: User = Depends(require_roles("student", "faculty", "college_admin", "maintenance")),
    db: Session = Depends(get_db),
):
    img = db.query(ComplaintImage).filter(ComplaintImage.id == image_id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Image not found.")
    complaint = db.query(Complaint).filter(Complaint.id == img.complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    _ensure_complaint_access(db, current_user, complaint)

    settings = get_settings()
    abs_path = Path(settings.UPLOAD_DIR) / img.file_path
    if not abs_path.exists():
        raise HTTPException(status_code=404, detail="Stored image file missing.")
    return FileResponse(abs_path, media_type=img.content_type, filename=img.file_name)


@router.get("/{complaint_id}")
def get_complaint_detail(
    complaint_id: int,
    current_user: User = Depends(require_roles("student", "faculty", "college_admin", "maintenance")),
    db: Session = Depends(get_db),
):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    _ensure_complaint_access(db, current_user, complaint)
    return _serialize_complaint_detail(complaint, db)


@router.post("/{complaint_id}/images", status_code=status.HTTP_201_CREATED)
async def upload_complaint_image(
    complaint_id: int,
    image_type: str = Form("initial"),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("student", "faculty", "college_admin", "maintenance")),
    db: Session = Depends(get_db),
):
    if image_type not in {"initial", "before", "after"}:
        raise HTTPException(status_code=400, detail="image_type must be initial, before, or after.")

    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    _ensure_complaint_access(db, current_user, complaint)

    file_name, rel_path, content_type = await save_complaint_image(
        file, current_user.college_id, complaint.id
    )
    img = ComplaintImage(
        college_id=current_user.college_id,
        complaint_id=complaint.id,
        uploaded_by_id=current_user.id,
        image_type=image_type,
        file_name=file_name,
        file_path=rel_path,
        content_type=content_type,
    )
    db.add(img)
    db.commit()
    db.refresh(img)
    return {
        "id": img.id,
        "image_type": img.image_type,
        "file_name": img.file_name,
        "url": f"/api/complaints/images/{img.id}",
    }


@router.patch("/{complaint_id}/review")
def admin_review_complaint(
    complaint_id: int,
    payload: AdminReviewRequest,
    request: Request,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    assert_same_college(current_user, complaint.college_id)

    if payload.department_id is not None:
        dept = (
            db.query(Department)
            .filter(Department.id == payload.department_id, Department.college_id == current_user.college_id)
            .first()
        )
        if not dept:
            raise HTTPException(status_code=400, detail="Department does not belong to your college.")
        complaint.department_id = dept.id

    if payload.category is not None:
        complaint.category = payload.category.strip()
    if payload.priority is not None:
        complaint.priority = payload.priority
        if payload.priority != "Critical":
            complaint.needs_human_safety_review = False

    old_status = complaint.status
    new_status = payload.status or ("Under Review" if old_status == "Submitted" else old_status)
    if new_status == "Rejected":
        if not payload.rejection_reason:
            raise HTTPException(status_code=400, detail="Rejection reason is required.")
        complaint.rejection_reason = payload.rejection_reason.strip()

    complaint.status = new_status
    complaint.ai_reviewed = True

    db.add(
        StatusHistory(
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            changed_by_id=current_user.id,
            from_status=old_status,
            to_status=new_status,
            note=payload.note or payload.rejection_reason or "Admin reviewed AI suggestions and updated triage.",
        )
    )

    create_notification(
        db,
        user_id=complaint.reporter_id,
        college_id=current_user.college_id,
        complaint_id=complaint.id,
        event_type="status_changed",
        title=f"Complaint Update: {complaint.tracking_id}",
        message=f"Status updated from {old_status} to {new_status}.",
    )

    log_audit(
        db,
        action="COMPLAINT_ADMIN_REVIEWED",
        resource_type="complaint",
        resource_id=str(complaint.id),
        actor_id=current_user.id,
        college_id=current_user.college_id,
        details={"from_status": old_status, "to_status": new_status, "priority": complaint.priority},
        ip_address=get_client_ip(request),
    )

    db.commit()
    db.refresh(complaint)
    return _serialize_complaint_detail(complaint, db)


@router.post("/{complaint_id}/assign")
def assign_complaint(
    complaint_id: int,
    payload: AssignComplaintRequest,
    request: Request,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    assert_same_college(current_user, complaint.college_id)

    staff = (
        db.query(User)
        .filter(
            User.id == payload.assigned_to_id,
            User.college_id == current_user.college_id,
            User.role == "maintenance",
            User.is_active.is_(True),
        )
        .first()
    )
    if not staff:
        raise HTTPException(
            status_code=404,
            detail="Active maintenance staff member not found in your college.",
        )

    if payload.priority:
        complaint.priority = payload.priority
    if payload.department_id is not None:
        dept = (
            db.query(Department)
            .filter(Department.id == payload.department_id, Department.college_id == current_user.college_id)
            .first()
        )
        if not dept:
            raise HTTPException(status_code=400, detail="Department does not belong to your college.")
        complaint.department_id = dept.id

    old_status = complaint.status
    complaint.status = "Assigned"
    complaint.ai_reviewed = True

    assignment = Assignment(
        college_id=current_user.college_id,
        complaint_id=complaint.id,
        assigned_to_id=staff.id,
        assigned_by_id=current_user.id,
        status="pending_acceptance",
        work_notes=payload.note,
    )
    db.add(assignment)

    db.add(
        StatusHistory(
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            changed_by_id=current_user.id,
            from_status=old_status,
            to_status="Assigned",
            note=f"Assigned to {staff.full_name}. {payload.note or ''}".strip(),
        )
    )

    create_notification(
        db,
        user_id=staff.id,
        college_id=current_user.college_id,
        complaint_id=complaint.id,
        event_type="complaint_assigned",
        title=f"New Assignment: {complaint.tracking_id}",
        message=f"You have been assigned '{complaint.title}' ({complaint.priority} priority) at {complaint.location_text}.",
    )
    create_notification(
        db,
        user_id=complaint.reporter_id,
        college_id=current_user.college_id,
        complaint_id=complaint.id,
        event_type="complaint_assigned",
        title=f"Technician Assigned: {complaint.tracking_id}",
        message=f"Your complaint has been assigned to {staff.full_name}.",
    )

    log_audit(
        db,
        action="COMPLAINT_ASSIGNED",
        resource_type="complaint",
        resource_id=str(complaint.id),
        actor_id=current_user.id,
        college_id=current_user.college_id,
        details={"assigned_to_id": staff.id, "tracking_id": complaint.tracking_id},
        ip_address=get_client_ip(request),
    )

    db.commit()
    db.refresh(complaint)
    return _serialize_complaint_detail(complaint, db)


@router.post("/{complaint_id}/escalate")
def escalate_complaint(
    complaint_id: int,
    payload: EscalateComplaintRequest,
    request: Request,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    assert_same_college(current_user, complaint.college_id)

    complaint.escalated = True
    complaint.priority = payload.priority
    complaint.escalation_reason = payload.reason.strip()

    db.add(
        StatusHistory(
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            changed_by_id=current_user.id,
            from_status=complaint.status,
            to_status=complaint.status,
            note=f"Escalated ({payload.priority}): {complaint.escalation_reason}",
        )
    )

    create_notification(
        db,
        user_id=complaint.reporter_id,
        college_id=current_user.college_id,
        complaint_id=complaint.id,
        event_type="critical_escalation",
        title=f"Complaint Escalated: {complaint.tracking_id}",
        message=f"Your complaint has been escalated to {payload.priority} priority for rapid action.",
    )

    log_audit(
        db,
        action="COMPLAINT_ESCALATED",
        resource_type="complaint",
        resource_id=str(complaint.id),
        actor_id=current_user.id,
        college_id=current_user.college_id,
        details={"priority": payload.priority, "reason": complaint.escalation_reason},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(complaint)
    return _serialize_complaint_detail(complaint, db)


@router.post("/{complaint_id}/link-duplicate")
def link_duplicate_complaint(
    complaint_id: int,
    payload: LinkDuplicateRequest,
    request: Request,
    current_user: User = Depends(require_roles("college_admin")),
    db: Session = Depends(get_db),
):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    assert_same_college(current_user, complaint.college_id)

    if payload.duplicate_of_id is not None:
        if payload.duplicate_of_id == complaint.id:
            raise HTTPException(status_code=400, detail="Cannot link a complaint to itself.")
        primary = (
            db.query(Complaint)
            .filter(
                Complaint.id == payload.duplicate_of_id,
                Complaint.college_id == current_user.college_id,
            )
            .first()
        )
        if not primary:
            raise HTTPException(status_code=404, detail="Target primary complaint not found in your college.")
        complaint.duplicate_of_id = primary.id
        note = f"Linked as related/duplicate to {primary.tracking_id} (original record preserved). {payload.note or ''}".strip()
    else:
        complaint.duplicate_of_id = None
        note = "Duplicate link cleared by administrator."

    db.add(
        StatusHistory(
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            changed_by_id=current_user.id,
            from_status=complaint.status,
            to_status=complaint.status,
            note=note,
        )
    )
    log_audit(
        db,
        action="COMPLAINT_DUPLICATE_LINKED",
        resource_type="complaint",
        resource_id=str(complaint.id),
        actor_id=current_user.id,
        college_id=current_user.college_id,
        details={"duplicate_of_id": payload.duplicate_of_id},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(complaint)
    return _serialize_complaint_detail(complaint, db)


@router.post("/{complaint_id}/maintenance-action")
def maintenance_action(
    complaint_id: int,
    payload: MaintenanceActionRequest,
    request: Request,
    current_user: User = Depends(require_roles("maintenance")),
    db: Session = Depends(get_db),
):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    assert_same_college(current_user, complaint.college_id)

    assignment = (
        db.query(Assignment)
        .filter(
            Assignment.complaint_id == complaint.id,
            Assignment.assigned_to_id == current_user.id,
        )
        .order_by(Assignment.created_at.desc())
        .first()
    )
    if not assignment:
        raise HTTPException(status_code=403, detail="This complaint is not assigned to you.")

    old_status = complaint.status
    note = (payload.reason_or_note or "").strip()

    if payload.action == "accept":
        assignment.status = "accepted"
        assignment.accepted_at = _utcnow()
        complaint.status = "In Progress"
        history_note = f"Assignment accepted by {current_user.full_name}. {note}".strip()
    elif payload.action == "reject":
        if not note:
            raise HTTPException(status_code=400, detail="Please provide a reason for rejecting the assignment.")
        assignment.status = "rejected"
        assignment.rejection_reason = note
        complaint.status = "Under Review"
        history_note = f"Assignment rejected by {current_user.full_name}: {note}"
        notify_college_admins(
            db,
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            event_type="assignment_rejected",
            title=f"Assignment Rejected: {complaint.tracking_id}",
            message=f"{current_user.full_name} rejected assignment: {note}",
        )
    elif payload.action == "progress":
        if assignment.status == "rejected":
            raise HTTPException(status_code=400, detail="Cannot update progress on a rejected assignment.")
        if assignment.status == "pending_acceptance":
            assignment.status = "accepted"
            assignment.accepted_at = _utcnow()
        complaint.status = "In Progress"
        assignment.work_notes = ((assignment.work_notes or "") + f"\n[{_utcnow().strftime('%Y-%m-%d %H:%M')}] {note}").strip()
        history_note = note or "Maintenance work in progress."
    elif payload.action == "complete":
        if assignment.status == "rejected":
            raise HTTPException(status_code=400, detail="Cannot complete a rejected assignment.")
        assignment.status = "completed"
        assignment.completed_at = _utcnow()
        if note:
            assignment.work_notes = ((assignment.work_notes or "") + f"\n[Completed] {note}").strip()
        complaint.status = "Resolved"
        complaint.resolved_at = _utcnow()
        history_note = f"Work completed by {current_user.full_name}. {note}".strip()
        notify_college_admins(
            db,
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            event_type="complaint_resolved",
            title=f"Ready for Verification: {complaint.tracking_id}",
            message=f"{current_user.full_name} marked '{complaint.title}' as Resolved. Please verify & request feedback.",
        )
        create_notification(
            db,
            user_id=complaint.reporter_id,
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            event_type="feedback_request",
            title=f"Complaint Resolved: {complaint.tracking_id}",
            message="Maintenance work has been completed. Please inspect and share your feedback.",
        )

    db.add(
        StatusHistory(
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            changed_by_id=current_user.id,
            from_status=old_status,
            to_status=complaint.status,
            note=history_note,
        )
    )

    if payload.action in {"accept", "progress"}:
        create_notification(
            db,
            user_id=complaint.reporter_id,
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            event_type="status_changed",
            title=f"Work Update: {complaint.tracking_id}",
            message=f"Status is now {complaint.status}: {history_note}",
        )

    db.commit()
    db.refresh(complaint)
    return _serialize_complaint_detail(complaint, db)


@router.post("/{complaint_id}/verify")
def verify_or_reopen_complaint(
    complaint_id: int,
    payload: VerifyResolutionRequest,
    request: Request,
    current_user: User = Depends(require_roles("student", "faculty", "college_admin")),
    db: Session = Depends(get_db),
):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    assert_same_college(current_user, complaint.college_id)

    if payload.action in {"verify_resolve", "close"} and current_user.role != "college_admin":
        raise HTTPException(status_code=403, detail="Only college administrators can verify and close complaints.")
    if payload.action == "reopen" and current_user.role != "college_admin" and complaint.reporter_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the reporter or college administrator can reopen this complaint.")

    old_status = complaint.status
    if payload.action == "verify_resolve":
        complaint.status = "Resolved"
        complaint.resolved_at = complaint.resolved_at or _utcnow()
        note = payload.note or "Resolution verified by administrator."
    elif payload.action == "close":
        complaint.status = "Closed"
        complaint.resolved_at = complaint.resolved_at or _utcnow()
        complaint.closed_at = _utcnow()
        note = payload.note or "Complaint verified and closed."
    elif payload.action == "reopen":
        if not payload.note:
            raise HTTPException(status_code=400, detail="Please provide a reason for reopening.")
        complaint.status = "Reopened"
        complaint.resolved_at = None
        complaint.closed_at = None
        note = f"Reopened: {payload.note.strip()}"
        notify_college_admins(
            db,
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            event_type="complaint_reopened",
            title=f"Complaint Reopened: {complaint.tracking_id}",
            message=f"{current_user.full_name} reopened '{complaint.title}': {payload.note.strip()}",
        )

    db.add(
        StatusHistory(
            college_id=current_user.college_id,
            complaint_id=complaint.id,
            changed_by_id=current_user.id,
            from_status=old_status,
            to_status=complaint.status,
            note=note,
        )
    )
    create_notification(
        db,
        user_id=complaint.reporter_id,
        college_id=current_user.college_id,
        complaint_id=complaint.id,
        event_type="status_changed",
        title=f"Complaint {complaint.status}: {complaint.tracking_id}",
        message=note,
    )
    log_audit(
        db,
        action=f"COMPLAINT_{payload.action.upper()}",
        resource_type="complaint",
        resource_id=str(complaint.id),
        actor_id=current_user.id,
        college_id=current_user.college_id,
        details={"from_status": old_status, "to_status": complaint.status},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(complaint)
    return _serialize_complaint_detail(complaint, db)


@router.post("/{complaint_id}/feedback", status_code=status.HTTP_201_CREATED)
def submit_feedback(
    complaint_id: int,
    payload: FeedbackCreate,
    current_user: User = Depends(require_roles("student", "faculty", "college_admin")),
    db: Session = Depends(get_db),
):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    assert_same_college(current_user, complaint.college_id)

    if complaint.reporter_id != current_user.id and current_user.role != "college_admin":
        raise HTTPException(status_code=403, detail="Only the complaint reporter can submit resolution feedback.")

    if complaint.status not in {"Resolved", "Closed"}:
        raise HTTPException(status_code=400, detail="Feedback can only be submitted after resolution.")

    if complaint.feedback:
        raise HTTPException(status_code=409, detail="Feedback has already been submitted for this complaint.")

    fb = Feedback(
        college_id=current_user.college_id,
        complaint_id=complaint.id,
        user_id=current_user.id,
        rating=payload.rating,
        comment=payload.comment.strip() if payload.comment else None,
    )
    db.add(fb)
    notify_college_admins(
        db,
        college_id=current_user.college_id,
        complaint_id=complaint.id,
        event_type="feedback_received",
        title=f"Feedback Received: {complaint.tracking_id}",
        message=f"Rated {payload.rating}/5 by {current_user.full_name}.",
    )
    db.commit()
    db.refresh(fb)
    return {"id": fb.id, "rating": fb.rating, "comment": fb.comment, "created_at": fb.created_at}
