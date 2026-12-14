"""Real-time analytics endpoints computed strictly from authenticated college records."""

from collections import Counter, defaultdict
from datetime import timezone
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import require_roles
from app.models import Assignment, Building, Complaint, Department, User

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])

PENDING_STATUSES = {"Submitted", "Under Review", "Assigned", "In Progress", "Reopened"}
RESOLVED_STATUSES = {"Resolved", "Closed"}


@router.get("/dashboard")
def get_dashboard_analytics(
    current_user: User = Depends(require_roles("student", "faculty", "college_admin", "maintenance")),
    db: Session = Depends(get_db),
):
    """Compute real-time analytics scoped by college_id and user role."""
    college_id = current_user.college_id
    q = db.query(Complaint).filter(Complaint.college_id == college_id)

    if current_user.role == "student":
        q = q.filter(Complaint.reporter_id == current_user.id)
    elif current_user.role == "faculty":
        if current_user.department_id:
            q = q.filter(
                (Complaint.reporter_id == current_user.id)
                | (Complaint.department_id == current_user.department_id)
            )
        else:
            q = q.filter(Complaint.reporter_id == current_user.id)
    elif current_user.role == "maintenance":
        assigned_ids = db.query(Assignment.complaint_id).filter(
            Assignment.college_id == college_id,
            Assignment.assigned_to_id == current_user.id,
        )
        q = q.filter(Complaint.id.in_(assigned_ids))

    complaints = q.all()
    total = len(complaints)
    pending = sum(1 for c in complaints if c.status in PENDING_STATUSES)
    resolved = sum(1 for c in complaints if c.status in RESOLVED_STATUSES)
    critical = sum(
        1 for c in complaints if c.priority == "Critical" and c.status in PENDING_STATUSES
    )

    status_dist = dict(Counter(c.status for c in complaints))
    category_dist = dict(Counter(c.category for c in complaints))
    priority_dist = dict(Counter(c.priority for c in complaints))

    dept_map = {
        d.id: d.name for d in db.query(Department).filter(Department.college_id == college_id).all()
    }
    bld_map = {
        b.id: b.name for b in db.query(Building).filter(Building.college_id == college_id).all()
    }

    department_dist = dict(
        Counter(dept_map.get(c.department_id, "Unassigned") for c in complaints)
    )
    building_dist = dict(
        Counter(bld_map.get(c.building_id, "Unspecified") for c in complaints)
    )

    # Monthly trends (YYYY-MM)
    monthly_counter: dict[str, int] = defaultdict(int)
    res_hours = []
    for c in complaints:
        if c.created_at:
            monthly_counter[c.created_at.strftime("%Y-%m")] += 1
        if c.resolved_at and c.created_at:
            start = c.created_at if c.created_at.tzinfo else c.created_at.replace(tzinfo=timezone.utc)
            end = c.resolved_at if c.resolved_at.tzinfo else c.resolved_at.replace(tzinfo=timezone.utc)
            hrs = (end - start).total_seconds() / 3600.0
            if hrs >= 0:
                res_hours.append(hrs)

    monthly_trends = [
        {"month": m, "count": monthly_counter[m]} for m in sorted(monthly_counter.keys())
    ]
    avg_resolution_hours = round(sum(res_hours) / len(res_hours), 2) if res_hours else None

    # Staff workload (only for college_admin)
    staff_workload = []
    if current_user.role == "college_admin":
        staff_users = (
            db.query(User)
            .filter(User.college_id == college_id, User.role == "maintenance")
            .all()
        )
        assignments = db.query(Assignment).filter(Assignment.college_id == college_id).all()
        by_staff = defaultdict(list)
        for a in assignments:
            by_staff[a.assigned_to_id].append(a)
        for st in staff_users:
            items = by_staff.get(st.id, [])
            staff_workload.append(
                {
                    "staff_id": st.id,
                    "staff_name": st.full_name,
                    "total_assigned": len(items),
                    "active": sum(1 for a in items if a.status in {"pending_acceptance", "accepted"}),
                    "completed": sum(1 for a in items if a.status == "completed"),
                    "rejected": sum(1 for a in items if a.status == "rejected"),
                }
            )

    return {
        "summary": {
            "total": total,
            "pending": pending,
            "resolved": resolved,
            "critical_open": critical,
            "average_resolution_hours": avg_resolution_hours,
        },
        "status_distribution": status_dist,
        "category_distribution": category_dist,
        "priority_distribution": priority_dist,
        "department_distribution": department_dist,
        "building_distribution": building_dist,
        "monthly_trends": monthly_trends,
        "staff_workload": staff_workload,
    }
