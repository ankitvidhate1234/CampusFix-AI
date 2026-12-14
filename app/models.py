"""SQLAlchemy ORM models for all 12 CampusFix AI relational tables."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class College(Base, TimestampMixin):
    __tablename__ = "colleges"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    code = Column(String(32), unique=True, nullable=False, index=True)
    domain = Column(String(150), nullable=True)
    address = Column(String(300), nullable=True)
    city = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    contact_email = Column(String(200), nullable=False)
    contact_phone = Column(String(40), nullable=True)
    status = Column(String(20), default="active", nullable=False, index=True)  # pending | active | suspended

    users = relationship("User", back_populates="college", cascade="all, delete-orphan")
    departments = relationship("Department", back_populates="college", cascade="all, delete-orphan")
    buildings = relationship("Building", back_populates="college", cascade="all, delete-orphan")
    complaints = relationship("Complaint", back_populates="college", cascade="all, delete-orphan")


class Department(Base, TimestampMixin):
    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("college_id", "name", name="uq_department_college_name"),
    )

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    code = Column(String(32), nullable=False)
    description = Column(String(300), nullable=True)

    college = relationship("College", back_populates="departments")
    users = relationship("User", back_populates="department")
    complaints = relationship("Complaint", back_populates="department")


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(200), unique=True, nullable=False, index=True)
    password_hash = Column(String(256), nullable=False)
    role = Column(String(30), nullable=False, index=True)  # student | faculty | college_admin | maintenance | super_admin
    phone = Column(String(40), nullable=True)
    preferred_language = Column(String(10), default="en", nullable=False)  # en | hi | mr
    is_active = Column(Boolean, default=True, nullable=False)

    college = relationship("College", back_populates="users")
    department = relationship("Department", back_populates="users")
    reported_complaints = relationship("Complaint", back_populates="reporter", foreign_keys="Complaint.reporter_id")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")


class Building(Base, TimestampMixin):
    __tablename__ = "buildings"
    __table_args__ = (
        UniqueConstraint("college_id", "name", name="uq_building_college_name"),
    )

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    code = Column(String(32), nullable=False)
    floors_count = Column(Integer, default=3, nullable=False)

    college = relationship("College", back_populates="buildings")
    locations = relationship("Location", back_populates="building", cascade="all, delete-orphan")
    complaints = relationship("Complaint", back_populates="building")


class Location(Base, TimestampMixin):
    __tablename__ = "locations"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    floor = Column(String(50), nullable=False)
    room_number = Column(String(60), nullable=False)
    room_type = Column(String(80), default="Classroom", nullable=False)

    building = relationship("Building", back_populates="locations")
    complaints = relationship("Complaint", back_populates="location")


class Complaint(Base, TimestampMixin):
    __tablename__ = "complaints"
    __table_args__ = (
        Index("ix_complaints_college_status", "college_id", "status"),
        Index("ix_complaints_college_priority", "college_id", "priority"),
        Index("ix_complaints_college_category", "college_id", "category"),
    )

    id = Column(Integer, primary_key=True, index=True)
    tracking_id = Column(String(40), unique=True, nullable=False, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    reporter_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="SET NULL"), nullable=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id", ondelete="SET NULL"), nullable=True, index=True)
    location_text = Column(String(250), nullable=False)

    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    language = Column(String(10), default="en", nullable=False)
    normalized_description = Column(Text, nullable=True)

    category = Column(String(80), default="General Maintenance", nullable=False)
    priority = Column(String(20), default="Medium", nullable=False)  # Critical | High | Medium | Low
    status = Column(String(30), default="Submitted", nullable=False)
    # Submitted | Under Review | Assigned | In Progress | Resolved | Closed | Reopened | Rejected

    ai_suggested_category = Column(String(80), nullable=True)
    ai_suggested_department = Column(String(120), nullable=True)
    ai_suggested_priority = Column(String(20), nullable=True)
    ai_keywords = Column(Text, nullable=True)  # JSON array
    ai_summary = Column(Text, nullable=True)
    ai_confidence_note = Column(String(250), nullable=True)
    ai_mode = Column(String(20), nullable=True)  # gemini | fallback
    ai_reviewed = Column(Boolean, default=False, nullable=False)
    needs_human_safety_review = Column(Boolean, default=False, nullable=False)

    escalated = Column(Boolean, default=False, nullable=False)
    escalation_reason = Column(Text, nullable=True)
    rejection_reason = Column(Text, nullable=True)

    duplicate_of_id = Column(Integer, ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True)
    suggested_duplicate_ids = Column(Text, nullable=True)  # JSON list

    resolved_at = Column(DateTime(timezone=True), nullable=True)
    closed_at = Column(DateTime(timezone=True), nullable=True)

    college = relationship("College", back_populates="complaints")
    reporter = relationship("User", back_populates="reported_complaints", foreign_keys=[reporter_id])
    department = relationship("Department", back_populates="complaints")
    building = relationship("Building", back_populates="complaints")
    location = relationship("Location", back_populates="complaints")
    images = relationship("ComplaintImage", back_populates="complaint", cascade="all, delete-orphan")
    assignments = relationship("Assignment", back_populates="complaint", cascade="all, delete-orphan")
    status_history = relationship("StatusHistory", back_populates="complaint", cascade="all, delete-orphan")
    feedback = relationship("Feedback", back_populates="complaint", uselist=False, cascade="all, delete-orphan")


class ComplaintImage(Base, TimestampMixin):
    __tablename__ = "complaint_images"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True)
    uploaded_by_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    image_type = Column(String(20), default="initial", nullable=False)  # initial | before | after
    file_name = Column(String(200), nullable=False)
    file_path = Column(String(350), nullable=False)
    content_type = Column(String(80), nullable=False)

    complaint = relationship("Complaint", back_populates="images")


class Assignment(Base, TimestampMixin):
    __tablename__ = "assignments"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_to_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_by_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(30), default="pending_acceptance", nullable=False)
    # pending_acceptance | accepted | rejected | completed
    rejection_reason = Column(Text, nullable=True)
    work_notes = Column(Text, nullable=True)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    complaint = relationship("Complaint", back_populates="assignments")
    assigned_to = relationship("User", foreign_keys=[assigned_to_id])
    assigned_by = relationship("User", foreign_keys=[assigned_by_id])


class StatusHistory(Base, TimestampMixin):
    __tablename__ = "status_history"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True)
    changed_by_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    from_status = Column(String(30), nullable=True)
    to_status = Column(String(30), nullable=False)
    note = Column(Text, nullable=True)

    complaint = relationship("Complaint", back_populates="status_history")
    changed_by = relationship("User", foreign_keys=[changed_by_id])


class Feedback(Base, TimestampMixin):
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, unique=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    rating = Column(Integer, nullable=False)
    comment = Column(Text, nullable=True)

    complaint = relationship("Complaint", back_populates="feedback")
    user = relationship("User")


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read", "user_id", "is_read"),
    )

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True)
    event_type = Column(String(60), nullable=False)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    channel = Column(String(30), default="in_app", nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)

    user = relationship("User", back_populates="notifications")


class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=True, index=True)
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(60), nullable=False)
    resource_id = Column(String(60), nullable=True)
    details = Column(Text, nullable=True)
    ip_address = Column(String(60), nullable=True)
