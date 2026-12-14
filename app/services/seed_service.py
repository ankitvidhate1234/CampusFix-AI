"""Optional demo data seeder for hackathon evaluation (active only when DEMO_MODE=true)."""

import json
import os
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.config import get_settings
from app.models import (
    Assignment,
    Building,
    College,
    Complaint,
    Department,
    Feedback,
    Location,
    StatusHistory,
    User,
)
from app.routers.auth import DEFAULT_DEPARTMENTS
from app.security import hash_password
from app.services.ai_service import analyze_complaint_text, find_duplicate_candidates
from app.services.notification_service import create_notification


def seed_demo_data(db: Session) -> None:
    """Seed two isolated demo colleges and realistic workflow data if DB is empty."""
    settings = get_settings()
    if not settings.DEMO_MODE:
        return

    if db.query(College).count() > 0:
        return

    demo_pw = os.getenv("DEMO_PASSWORD", "CampusDemo#2026")
    super_email = os.getenv("SUPER_ADMIN_EMAIL", "platform.admin@campusfix.demo")
    super_pw = os.getenv("SUPER_ADMIN_PASSWORD", demo_pw)

    # 1. Platform Super Admin (no college_id)
    super_admin = User(
        college_id=None,
        full_name="Platform Super Admin",
        email=super_email,
        password_hash=hash_password(super_pw),
        role="super_admin",
        preferred_language="en",
        is_active=True,
    )
    db.add(super_admin)

    # 2. College A: Horizon Institute of Technology (HIT01)
    college_a = College(
        name="Horizon Institute of Technology",
        code="HIT01",
        domain="horizon.edu.demo",
        address="12 Innovation Park Road",
        city="Pune",
        state="Maharashtra",
        contact_email="facilities@horizon.edu.demo",
        contact_phone="+91-20-5550101",
        status="active",
    )
    # 3. College B: Sahyadri College of Engineering (SCE02)
    college_b = College(
        name="Sahyadri College of Engineering",
        code="SCE02",
        domain="sahyadri.edu.demo",
        address="44 University Campus Avenue",
        city="Nashik",
        state="Maharashtra",
        contact_email="campus@sahyadri.edu.demo",
        contact_phone="+91-253-5550202",
        status="active",
    )
    db.add_all([college_a, college_b])
    db.flush()

    depts_a = {}
    for name, code, desc in DEFAULT_DEPARTMENTS:
        d = Department(college_id=college_a.id, name=name, code=code, description=desc)
        db.add(d)
        db.flush()
        depts_a[name] = d

    depts_b = {}
    for name, code, desc in DEFAULT_DEPARTMENTS:
        d = Department(college_id=college_b.id, name=name, code=code, description=desc)
        db.add(d)
        db.flush()
        depts_b[name] = d

    # Buildings & Locations for College A
    bld_a1 = Building(college_id=college_a.id, name="Academic Block A", code="ABA", floors_count=4)
    bld_a2 = Building(college_id=college_a.id, name="Central Library", code="LIB", floors_count=3)
    bld_a3 = Building(college_id=college_a.id, name="Hostel North Wing", code="HNW", floors_count=5)
    db.add_all([bld_a1, bld_a2, bld_a3])
    db.flush()

    loc_a_101 = Location(college_id=college_a.id, building_id=bld_a1.id, floor="1st Floor", room_number="101", room_type="Classroom")
    loc_a_204 = Location(college_id=college_a.id, building_id=bld_a1.id, floor="2nd Floor", room_number="204", room_type="Classroom")
    loc_a_lab = Location(college_id=college_a.id, building_id=bld_a1.id, floor="3rd Floor", room_number="302", room_type="Laboratory")
    loc_a_lib = Location(college_id=college_a.id, building_id=bld_a2.id, floor="Ground Floor", room_number="Reading Hall", room_type="Library")
    loc_a_hos = Location(college_id=college_a.id, building_id=bld_a3.id, floor="2nd Floor", room_number="W-210", room_type="Washroom")
    db.add_all([loc_a_101, loc_a_204, loc_a_lab, loc_a_lib, loc_a_hos])

    # Buildings & Locations for College B
    bld_b1 = Building(college_id=college_b.id, name="Science & Tech Tower", code="STT", floors_count=4)
    db.add(bld_b1)
    db.flush()
    loc_b_105 = Location(college_id=college_b.id, building_id=bld_b1.id, floor="1st Floor", room_number="105", room_type="Classroom")
    db.add(loc_b_105)
    db.flush()

    # Users for College A
    admin_a = User(
        college_id=college_a.id,
        full_name="Meera Deshmukh",
        email="admin@horizon.edu.demo",
        password_hash=hash_password(demo_pw),
        role="college_admin",
        preferred_language="en",
    )
    student_a = User(
        college_id=college_a.id,
        department_id=depts_a["IT & Network"].id,
        full_name="Aarav Kulkarni",
        email="student@horizon.edu.demo",
        password_hash=hash_password(demo_pw),
        role="student",
        preferred_language="en",
    )
    student_a2 = User(
        college_id=college_a.id,
        department_id=depts_a["Electrical & Power"].id,
        full_name="Priya Joshi",
        email="priya.student@horizon.edu.demo",
        password_hash=hash_password(demo_pw),
        role="student",
        preferred_language="hi",
    )
    faculty_a = User(
        college_id=college_a.id,
        department_id=depts_a["Lab Equipment"].id,
        full_name="Prof. Rajesh Nair",
        email="faculty@horizon.edu.demo",
        password_hash=hash_password(demo_pw),
        role="faculty",
        preferred_language="en",
    )
    staff_a1 = User(
        college_id=college_a.id,
        department_id=depts_a["Electrical & Power"].id,
        full_name="Vikram Patil",
        email="maintenance@horizon.edu.demo",
        password_hash=hash_password(demo_pw),
        role="maintenance",
        preferred_language="mr",
    )
    staff_a2 = User(
        college_id=college_a.id,
        department_id=depts_a["Plumbing & Water"].id,
        full_name="Suresh Verma",
        email="plumbing.staff@horizon.edu.demo",
        password_hash=hash_password(demo_pw),
        role="maintenance",
        preferred_language="hi",
    )

    # Users for College B (Tenant Isolation Demonstration)
    admin_b = User(
        college_id=college_b.id,
        full_name="Dr. Kavita Rao",
        email="admin@sahyadri.edu.demo",
        password_hash=hash_password(demo_pw),
        role="college_admin",
        preferred_language="en",
    )
    student_b = User(
        college_id=college_b.id,
        department_id=depts_b["IT & Network"].id,
        full_name="Rohan Shinde",
        email="student@sahyadri.edu.demo",
        password_hash=hash_password(demo_pw),
        role="student",
        preferred_language="en",
    )
    db.add_all([admin_a, student_a, student_a2, faculty_a, staff_a1, staff_a2, admin_b, student_b])
    db.flush()

    now = datetime.now(timezone.utc)

    def _create_sample_complaint(
        *,
        college: College,
        tracking_id: str,
        reporter: User,
        title: str,
        description: str,
        language: str,
        building: Building,
        location: Location,
        dept: Department,
        status_val: str,
        created_days_ago: int,
        resolved_hours_later: int | None = None,
        staff: User | None = None,
        dept_names: list[str],
    ) -> Complaint:
        loc_text = f"{building.name} | {location.floor} - {location.room_type} {location.room_number}"
        ai = analyze_complaint_text(
            title=title,
            description=description,
            location_text=loc_text,
            language=language,
            available_departments=dept_names,
        )
        dups = find_duplicate_candidates(
            db,
            college_id=college.id,
            title=title,
            description=description,
            location_text=loc_text,
        )
        created_at = now - timedelta(days=created_days_ago)
        resolved_at = (
            created_at + timedelta(hours=resolved_hours_later)
            if resolved_hours_later is not None
            else None
        )
        comp = Complaint(
            tracking_id=tracking_id,
            college_id=college.id,
            reporter_id=reporter.id,
            department_id=dept.id,
            building_id=building.id,
            location_id=location.id,
            location_text=loc_text,
            title=title,
            description=description,
            language=ai["detected_language"],
            normalized_description=ai["normalized_description"],
            category=ai["suggested_category"],
            priority=ai["suggested_priority"],
            status=status_val,
            ai_suggested_category=ai["suggested_category"],
            ai_suggested_department=ai["suggested_department"],
            ai_suggested_priority=ai["suggested_priority"],
            ai_keywords=json.dumps(ai["keywords"]),
            ai_summary=ai["summary"],
            ai_confidence_note=ai["confidence_note"],
            ai_mode=ai["ai_mode"],
            ai_reviewed=(status_val != "Submitted"),
            needs_human_safety_review=ai["needs_human_safety_review"],
            suggested_duplicate_ids=json.dumps(dups),
            created_at=created_at,
            updated_at=resolved_at or created_at,
            resolved_at=resolved_at,
            closed_at=resolved_at if status_val == "Closed" else None,
        )
        db.add(comp)
        db.flush()

        db.add(
            StatusHistory(
                college_id=college.id,
                complaint_id=comp.id,
                changed_by_id=reporter.id,
                from_status=None,
                to_status="Submitted",
                note="Complaint submitted.",
                created_at=created_at,
            )
        )
        if staff and status_val in {"Assigned", "In Progress", "Resolved", "Closed"}:
            a_status = "completed" if status_val in {"Resolved", "Closed"} else (
                "accepted" if status_val == "In Progress" else "pending_acceptance"
            )
            db.add(
                Assignment(
                    college_id=college.id,
                    complaint_id=comp.id,
                    assigned_to_id=staff.id,
                    assigned_by_id=admin_a.id if college.id == college_a.id else admin_b.id,
                    status=a_status,
                    work_notes="Inspection and repair workflow logged.",
                    accepted_at=created_at + timedelta(hours=1) if a_status != "pending_acceptance" else None,
                    completed_at=resolved_at,
                    created_at=created_at + timedelta(minutes=30),
                )
            )
            db.add(
                StatusHistory(
                    college_id=college.id,
                    complaint_id=comp.id,
                    changed_by_id=staff.id,
                    from_status="Submitted",
                    to_status=status_val,
                    note=f"Handled by {staff.full_name}.",
                    created_at=resolved_at or (created_at + timedelta(hours=2)),
                )
            )
        return comp

    dept_names_a = list(depts_a.keys())
    dept_names_b = list(depts_b.keys())

    # College A sample complaints (rich variety + duplicate pair + critical safety + multilingual)
    c1 = _create_sample_complaint(
        college=college_a,
        tracking_id="CMP-HIT01-0001",
        reporter=student_a,
        title="Ceiling fan not working in Room 101",
        description="Fan not working in Room 101 since morning lecture. Students are experiencing heat.",
        language="en",
        building=bld_a1,
        location=loc_a_101,
        dept=depts_a["Electrical & Power"],
        status_val="In Progress",
        created_days_ago=6,
        staff=staff_a1,
        dept_names=dept_names_a,
    )
    # Duplicate candidate for c1
    _create_sample_complaint(
        college=college_a,
        tracking_id="CMP-HIT01-0002",
        reporter=student_a2,
        title="Classroom 101 ceiling fan is broken",
        description="The classroom 101 ceiling fan is broken and making a loud humming noise.",
        language="en",
        building=bld_a1,
        location=loc_a_101,
        dept=depts_a["Electrical & Power"],
        status_val="Submitted",
        created_days_ago=2,
        dept_names=dept_names_a,
    )
    # Critical safety issue
    _create_sample_complaint(
        college=college_a,
        tracking_id="CMP-HIT01-0003",
        reporter=faculty_a,
        title="Sparking power socket near lab bench",
        description="Exposed wire and short circuit sparks observed near power socket in Lab 302.",
        language="en",
        building=bld_a1,
        location=loc_a_lab,
        dept=depts_a["Campus Safety"],
        status_val="Assigned",
        created_days_ago=1,
        staff=staff_a1,
        dept_names=dept_names_a,
    )
    # Plumbing leak (resolved + feedback)
    c4 = _create_sample_complaint(
        college=college_a,
        tracking_id="CMP-HIT01-0004",
        reporter=student_a,
        title="Water leaking from ceiling in Classroom 204",
        description="There is water leaking from the ceiling in classroom 204 near the projector.",
        language="en",
        building=bld_a1,
        location=loc_a_204,
        dept=depts_a["Plumbing & Water"],
        status_val="Closed",
        created_days_ago=10,
        resolved_hours_later=8,
        staff=staff_a2,
        dept_names=dept_names_a,
    )
    db.add(
        Feedback(
            college_id=college_a.id,
            complaint_id=c4.id,
            user_id=student_a.id,
            rating=5,
            comment="Leakage sealed quickly before afternoon classes.",
        )
    )
    # Hindi complaint
    _create_sample_complaint(
        college=college_a,
        tracking_id="CMP-HIT01-0005",
        reporter=student_a2,
        title="हॉस्टल वाशरूम में पानी का पाइप लीकेज",
        description="हॉस्टल वाशरूम में पाइप से पानी लगातार टपक रहा है और सफाई की जरूरत है।",
        language="hi",
        building=bld_a3,
        location=loc_a_hos,
        dept=depts_a["Plumbing & Water"],
        status_val="Resolved",
        created_days_ago=4,
        resolved_hours_later=12,
        staff=staff_a2,
        dept_names=dept_names_a,
    )
    # Library Wi-Fi complaint
    _create_sample_complaint(
        college=college_a,
        tracking_id="CMP-HIT01-0006",
        reporter=student_a,
        title="Wi-Fi router offline in Reading Hall",
        description="Campus Wi-Fi has no internet connection in Central Library Reading Hall.",
        language="en",
        building=bld_a2,
        location=loc_a_lib,
        dept=depts_a["IT & Network"],
        status_val="Under Review",
        created_days_ago=3,
        dept_names=dept_names_a,
    )

    # College B sample complaint (completely isolated from College A)
    _create_sample_complaint(
        college=college_b,
        tracking_id="CMP-SCE02-0001",
        reporter=student_b,
        title="Projector HDMI port damaged in Room 105",
        description="Classroom 105 projector cable and HDMI port are damaged and showing no signal.",
        language="en",
        building=bld_b1,
        location=loc_b_105,
        dept=depts_b["IT & Network"],
        status_val="Submitted",
        created_days_ago=1,
        dept_names=dept_names_b,
    )

    create_notification(
        db,
        user_id=student_a.id,
        college_id=college_a.id,
        complaint_id=c1.id,
        event_type="status_changed",
        title="Work In Progress: CMP-HIT01-0001",
        message="Vikram Patil has accepted your Room 101 ceiling fan complaint.",
    )
    create_notification(
        db,
        user_id=staff_a1.id,
        college_id=college_a.id,
        complaint_id=c1.id,
        event_type="complaint_assigned",
        title="Active Task: CMP-HIT01-0001",
        message="Ceiling fan repair in Academic Block A - Room 101.",
    )
    db.commit()
