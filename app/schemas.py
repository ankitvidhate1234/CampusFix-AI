"""Pydantic schemas for API request validation and structured responses."""

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


RoleType = Literal["student", "faculty", "college_admin", "maintenance", "super_admin"]
LanguageType = Literal["en", "hi", "mr"]
PriorityType = Literal["Critical", "High", "Medium", "Low"]
ComplaintStatusType = Literal[
    "Submitted",
    "Under Review",
    "Assigned",
    "In Progress",
    "Resolved",
    "Closed",
    "Reopened",
    "Rejected",
]


class CollegeRegisterRequest(BaseModel):
    college_name: str = Field(..., min_length=3, max_length=200)
    college_code: str = Field(..., min_length=2, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    domain: Optional[str] = Field(None, max_length=150)
    address: Optional[str] = Field(None, max_length=300)
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    contact_email: str = Field(..., min_length=5, max_length=200)
    contact_phone: Optional[str] = Field(None, max_length=40)

    admin_name: str = Field(..., min_length=2, max_length=150)
    admin_email: str = Field(..., min_length=5, max_length=200)
    admin_password: str = Field(..., min_length=8, max_length=128)
    admin_phone: Optional[str] = Field(None, max_length=40)


class UserRegisterRequest(BaseModel):
    college_code: str = Field(..., min_length=2, max_length=32)
    full_name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["student", "faculty"] = "student"
    department_id: Optional[int] = None
    phone: Optional[str] = Field(None, max_length=40)
    preferred_language: LanguageType = "en"


class AdminCreateUserRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["student", "faculty", "college_admin", "maintenance"]
    department_id: Optional[int] = None
    phone: Optional[str] = Field(None, max_length=40)
    preferred_language: LanguageType = "en"


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=200)
    password: str = Field(..., min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=150)
    phone: Optional[str] = Field(None, max_length=40)
    preferred_language: Optional[LanguageType] = None
    department_id: Optional[int] = None


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


class DepartmentCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    code: str = Field(..., min_length=2, max_length=32)
    description: Optional[str] = Field(None, max_length=300)


class BuildingCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    code: str = Field(..., min_length=1, max_length=32)
    floors_count: int = Field(default=3, ge=1, le=100)


class LocationCreate(BaseModel):
    building_id: int
    floor: str = Field(..., min_length=1, max_length=50)
    room_number: str = Field(..., min_length=1, max_length=60)
    room_type: str = Field(default="Classroom", min_length=2, max_length=80)


class CollegeUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=3, max_length=200)
    domain: Optional[str] = Field(None, max_length=150)
    address: Optional[str] = Field(None, max_length=300)
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    contact_email: Optional[str] = Field(None, max_length=200)
    contact_phone: Optional[str] = Field(None, max_length=40)


class SuperAdminCollegeStatusRequest(BaseModel):
    status: Literal["pending", "active", "suspended"]
    reason: Optional[str] = Field(None, max_length=300)


class ComplaintCreate(BaseModel):
    title: str = Field(..., min_length=4, max_length=200)
    description: str = Field(..., min_length=10, max_length=5000)
    language: LanguageType = "en"
    category: Optional[str] = Field(None, max_length=80)
    department_id: Optional[int] = None
    building_id: Optional[int] = None
    location_id: Optional[int] = None
    location_text: Optional[str] = Field(None, max_length=250)


class AdminReviewRequest(BaseModel):
    category: Optional[str] = Field(None, max_length=80)
    department_id: Optional[int] = None
    priority: Optional[PriorityType] = None
    status: Optional[Literal["Under Review", "Rejected"]] = None
    rejection_reason: Optional[str] = Field(None, max_length=1000)
    note: Optional[str] = Field(None, max_length=1000)


class AssignComplaintRequest(BaseModel):
    assigned_to_id: int
    priority: Optional[PriorityType] = None
    department_id: Optional[int] = None
    note: Optional[str] = Field(None, max_length=1000)


class EscalateComplaintRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=1000)
    priority: PriorityType = "Critical"


class LinkDuplicateRequest(BaseModel):
    duplicate_of_id: Optional[int] = None
    note: Optional[str] = Field(None, max_length=500)


class MaintenanceActionRequest(BaseModel):
    action: Literal["accept", "reject", "progress", "complete"]
    reason_or_note: Optional[str] = Field(None, max_length=2000)


class VerifyResolutionRequest(BaseModel):
    action: Literal["verify_resolve", "close", "reopen"]
    note: Optional[str] = Field(None, max_length=1000)


class FeedbackCreate(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=1000)


class AIAnalyzePreviewRequest(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    description: str = Field(..., min_length=5, max_length=5000)
    location_text: Optional[str] = Field(None, max_length=250)
    language: LanguageType = "en"


class AIAssistantRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1500)
    language: LanguageType = "en"


class UserAdminUpdateRequest(BaseModel):
    role: Optional[Literal["student", "faculty", "college_admin", "maintenance"]] = None
    department_id: Optional[int] = None
    is_active: Optional[bool] = None
