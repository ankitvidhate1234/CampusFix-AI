"""AI triage preview, Campus Assistant, AI Reports, and Predictive Maintenance endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import get_current_user, require_roles
from app.models import Department, User
from app.schemas import AIAnalyzePreviewRequest, AIAssistantRequest
from app.services.ai_service import (
    analyze_complaint_text,
    answer_campus_assistant,
    find_duplicate_candidates,
    generate_college_ai_report,
    generate_predictive_maintenance_insights,
)

router = APIRouter(prefix="/api/ai", tags=["AI Services"])


@router.post("/analyze-preview")
def ai_analyze_preview(
    payload: AIAnalyzePreviewRequest,
    current_user: User = Depends(require_roles("student", "faculty", "college_admin")),
    db: Session = Depends(get_db),
):
    """Preview AI classification, priority, safety flags, multilingual normalization, and duplicate suggestions."""
    dept_names = [
        d.name
        for d in db.query(Department).filter(Department.college_id == current_user.college_id).all()
    ]
    analysis = analyze_complaint_text(
        title=payload.title or payload.description[:60],
        description=payload.description,
        location_text=payload.location_text or "",
        language=payload.language,
        available_departments=dept_names,
    )
    duplicates = find_duplicate_candidates(
        db,
        college_id=current_user.college_id,
        title=payload.title or "",
        description=payload.description,
        location_text=payload.location_text or "",
    )
    return {**analysis, "suggested_duplicates": duplicates}


@router.post("/assistant")
def ai_campus_assistant(
    payload: AIAssistantRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Role- and college-scoped AI Campus Assistant grounded in live database records."""
    return answer_campus_assistant(
        db,
        user=current_user,
        question=payload.question,
        language=payload.language,
    )


@router.get("/reports")
def ai_generated_report(
    current_user: User = Depends(require_roles("college_admin", "faculty")),
    db: Session = Depends(get_db),
):
    """Generate an executive report strictly from real database records in the user's college."""
    return generate_college_ai_report(db, college_id=current_user.college_id)


@router.get("/predictive-maintenance")
def ai_predictive_maintenance(
    current_user: User = Depends(require_roles("college_admin", "faculty", "maintenance")),
    db: Session = Depends(get_db),
):
    """Return predictive recurrence indicators clearly separated from confirmed failures."""
    return generate_predictive_maintenance_insights(db, college_id=current_user.college_id)
