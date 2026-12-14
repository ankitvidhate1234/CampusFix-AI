"""Modular AI Service Layer for CampusFix AI.

Supports Google Gemini API when GEMINI_API_KEY is configured, and provides a
transparent, deterministic local NLP/heuristic fallback mode when running offline
or without an API key.
"""

import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Optional
import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.config import get_settings
from app.models import Assignment, Building, Complaint, Department, User

# Multilingual keyword translation dictionary (Hindi & Marathi -> English)
MULTILINGUAL_GLOSSARY = {
    # Hindi (Devanagari)
    "पानी": "water",
    "पाणी": "water",
    "लीक": "leak",
    "लीकेज": "leakage",
    "गळती": "leakage",
    "टपक": "dripping",
    "छत": "ceiling",
    "बिजली": "electricity",
    "वीज": "electricity",
    "पंखा": "fan",
    "लाइट": "light",
    "बत्ती": "light",
    "शॉर्ट": "short",
    "सर्किट": "circuit",
    "आग": "fire",
    "धुआं": "smoke",
    "धूर": "smoke",
    "तार": "wire",
    "शॉक": "electric shock",
    "झटका": "electric shock",
    "करंट": "electric current",
    "वाशरूम": "washroom",
    "शौचालय": "washroom",
    "स्वच्छताग्रह": "washroom",
    "गंदा": "dirty",
    "गंदगी": "dirty",
    "कचरा": "garbage",
    "साफ": "clean",
    "सफाई": "cleaning",
    "स्वच्छता": "cleanliness",
    "कुर्सी": "chair",
    "मेज": "desk",
    "बेंच": "bench",
    "दरवाजा": "door",
    "खिड़की": "window",
    "खिडकी": "window",
    "टूटा": "broken",
    "तुटलेले": "broken",
    "खराब": "not working",
    "बंद": "stopped working",
    "चल": "working",
    "नहीं": "not",
    "नाही": "not",
    "इंटरनेट": "internet",
    "वाईफाई": "wifi",
    "वायफाय": "wifi",
    "प्रोजेक्टर": "projector",
    "कंप्यूटर": "computer",
    "संगणक": "computer",
    "लैब": "lab",
    "प्रयोगशाला": "laboratory",
    "हॉस्टल": "hostel",
    "पुस्तकालय": "library",
    "ग्रंथालय": "library",
    "कक्षा": "classroom",
    "वर्ग": "classroom",
    "कमरा": "room",
    "खोली": "room",
    "पाइप": "pipe",
    "नल": "tap",
    "तोटी": "tap",
    "गैस": "gas",
    "रिसाव": "leak",
    "सुरक्षा": "safety",
}

CATEGORY_RULES = [
    (
        "Campus Safety",
        "Campus Safety",
        ["fire", "smoke", "spark", "short circuit", "live wire", "exposed wire", "electric shock", "gas leak", "chemical spill", "collapse", "hazard", "emergency", "exit blocked", "broken railing", "glass"],
    ),
    (
        "Electrical",
        "Electrical & Power",
        ["fan", "light", "bulb", "tube", "switch", "socket", "power", "electricity", "ac", "air conditioner", "wiring", "voltage", "mcb", "fuse", "generator", "inverter", "ceiling fan"],
    ),
    (
        "Plumbing",
        "Plumbing & Water",
        ["water", "leak", "leakage", "dripping", "pipe", "tap", "faucet", "drain", "clogged", "overflow", "tank", "sink", "toilet flush", "seepage", "damp"],
    ),
    (
        "IT & Network",
        "IT & Network",
        ["wifi", "wi-fi", "internet", "network", "lan", "router", "projector", "smartboard", "printer", "server", "slow connection", "no signal", "ethernet"],
    ),
    (
        "Lab Equipment",
        "Lab Equipment",
        ["lab", "laboratory", "microscope", "oscilloscope", "centrifuge", "workstation", "computer", "monitor", "keyboard", "equipment", "instrument", "fume hood", "spectrometer"],
    ),
    (
        "Housekeeping",
        "Housekeeping & Sanitation",
        ["washroom", "restroom", "toilet", "dirty", "clean", "cleanliness", "cleaning", "garbage", "trash", "smell", "odor", "dust", "sweep", "sanitation", "hygiene", "pest"],
    ),
    (
        "Civil & Furniture",
        "Civil & Furniture",
        ["chair", "desk", "bench", "table", "door", "window", "hinge", "lock", "ceiling", "wall", "crack", "plaster", "floor", "tile", "furniture", "blackboard", "whiteboard"],
    ),
]

CRITICAL_SAFETY_TERMS = {
    "fire",
    "smoke",
    "spark",
    "sparking",
    "short circuit",
    "live wire",
    "exposed wire",
    "electric shock",
    "electrocution",
    "gas leak",
    "chemical spill",
    "collapse",
    "ceiling falling",
    "flooding",
    "trapped",
    "hazard",
}

HIGH_URGENCY_TERMS = {
    "leak",
    "leakage",
    "dripping",
    "power out",
    "blackout",
    "no water",
    "overflow",
    "broken lock",
    "security",
    "server down",
    "urgent",
    "washroom",
    "examination",
    "exam",
    "lab",
}

STOPWORDS = {
    "the", "is", "in", "at", "of", "a", "an", "and", "or", "to", "from", "on", "for",
    "with", "there", "are", "was", "were", "this", "that", "it", "not", "my", "our",
    "please", "very", "here", "issue", "problem", "complaint", "campus", "fix",
}


def detect_language(text: str, hinted: str = "en") -> str:
    """Detect English vs Devanagari (Hindi/Marathi) text."""
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        # Basic Marathi vs Hindi markers
        marathi_markers = ("आहे", "नाही", "पाणी", "वीज", "गळती", "खोली", "तुटलेले", "स्वच्छता")
        if any(m in text for m in marathi_markers):
            return "mr"
        return hinted if hinted in {"hi", "mr"} else "hi"
    return hinted if hinted in {"en", "hi", "mr"} else "en"


def normalize_multilingual_text(text: str, source_lang: str) -> str:
    """Translate known Hindi/Marathi terms to English for normalized indexing & similarity."""
    if source_lang == "en" and not any("\u0900" <= ch <= "\u097f" for ch in text):
        return text.strip()

    normalized = text
    for src_term, en_term in MULTILINGUAL_GLOSSARY.items():
        if src_term in normalized:
            normalized = normalized.replace(src_term, f" {en_term} ")
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def _call_gemini_json(prompt: str) -> Optional[dict[str, Any]]:
    """Call Gemini REST API if GEMINI_API_KEY is configured. Returns parsed JSON or None."""
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        return None

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.GEMINI_MODEL}:generateContent"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }
    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(url, params={"key": settings.GEMINI_API_KEY}, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
    except Exception:
        return None


def _call_gemini_text(prompt: str) -> Optional[str]:
    """Call Gemini REST API for natural text output. Returns string or None."""
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        return None

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.GEMINI_MODEL}:generateContent"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3},
    }
    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(url, params={"key": settings.GEMINI_API_KEY}, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return None


def analyze_complaint_text(
    *,
    title: str,
    description: str,
    location_text: str = "",
    language: str = "en",
    available_departments: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Classify complaint, recommend priority, flag safety hazards, and normalize language."""
    detected_lang = detect_language(f"{title} {description}", language)
    normalized_desc = normalize_multilingual_text(description, detected_lang)
    combined_lower = f"{title} {normalized_desc} {location_text}".lower()

    # Try Gemini API first if configured
    gemini_prompt = (
        "You are an AI facility triage assistant for a college campus maintenance system.\n"
        "Analyze the following campus complaint and return strictly JSON with keys:\n"
        "category (one of: Electrical, Plumbing, IT & Network, Civil & Furniture, Housekeeping, Lab Equipment, Campus Safety, General Maintenance),\n"
        f"department (best match from: {available_departments or ['Electrical & Power', 'Plumbing & Water', 'IT & Network', 'Civil & Furniture', 'Housekeeping & Sanitation', 'Lab Equipment', 'Campus Safety', 'General Maintenance']}),\n"
        "priority (one of: Critical, High, Medium, Low),\n"
        "needs_human_safety_review (boolean, true if fire/shock/gas/structural/safety hazard),\n"
        "keywords (array of up to 6 concise keywords),\n"
        "summary (1 concise sentence in English),\n"
        "normalized_english (English translation/normalization of the description).\n\n"
        f"Title: {title}\nLocation: {location_text}\nLanguage: {detected_lang}\nDescription: {description}"
    )
    gemini_result = _call_gemini_json(gemini_prompt)

    if gemini_result and isinstance(gemini_result, dict) and gemini_result.get("category"):
        priority = gemini_result.get("priority", "Medium")
        if priority not in {"Critical", "High", "Medium", "Low"}:
            priority = "Medium"
        needs_safety = bool(gemini_result.get("needs_human_safety_review", False))
        # Safety guardrail: always enforce local safety check even when LLM responds
        if any(term in combined_lower for term in CRITICAL_SAFETY_TERMS):
            priority = "Critical"
            needs_safety = True
        return {
            "suggested_category": gemini_result.get("category", "General Maintenance"),
            "suggested_department": gemini_result.get("department", "General Maintenance"),
            "suggested_priority": priority,
            "needs_human_safety_review": needs_safety,
            "keywords": gemini_result.get("keywords", [])[:6],
            "summary": gemini_result.get("summary", title),
            "normalized_description": gemini_result.get("normalized_english", normalized_desc),
            "detected_language": detected_lang,
            "ai_mode": "gemini",
            "confidence_note": "Generated by Gemini AI (subject to administrator verification).",
        }

    # Deterministic Local NLP/Heuristic Fallback Mode
    best_category = "General Maintenance"
    best_department = "General Maintenance"
    best_hits = 0
    matched_keywords: list[str] = []

    for cat, dept, terms in CATEGORY_RULES:
        hits = [t for t in terms if t in combined_lower]
        if len(hits) > best_hits:
            best_hits = len(hits)
            best_category = cat
            best_department = dept
            matched_keywords = hits

    # Match against actual college department names if provided
    if available_departments:
        for d_name in available_departments:
            if best_department.split("&")[0].strip().lower() in d_name.lower():
                best_department = d_name
                break

    # Priority & safety evaluation
    needs_safety = any(term in combined_lower for term in CRITICAL_SAFETY_TERMS)
    if needs_safety:
        suggested_priority = "Critical"
    elif any(term in combined_lower for term in HIGH_URGENCY_TERMS) or (
        best_category == "Plumbing" and ("leak" in combined_lower or "ceiling" in combined_lower)
    ):
        suggested_priority = "High"
    elif any(w in combined_lower for w in ("minor", "cosmetic", "paint", "squeak", "slow")):
        suggested_priority = "Low"
    else:
        suggested_priority = "Medium"

    # Extract clean keywords
    tokens = re.findall(r"[a-z0-9]+", combined_lower)
    freq_tokens = [t for t in tokens if len(t) > 2 and t not in STOPWORDS]
    for tok in freq_tokens:
        if tok not in matched_keywords and len(matched_keywords) < 6:
            matched_keywords.append(tok)

    summary_loc = f" at {location_text}" if location_text else ""
    summary = f"{best_category} issue ({suggested_priority} suggested priority){summary_loc}: {title.strip()}."
    if needs_safety:
        confidence_note = (
            "Local Heuristic Fallback: Potential safety hazard detected — "
            "escalated for immediate human review."
        )
    else:
        confidence_note = (
            "Local Heuristic Fallback (no GEMINI_API_KEY set): "
            "Suggested triage subject to administrator review."
        )

    return {
        "suggested_category": best_category,
        "suggested_department": best_department,
        "suggested_priority": suggested_priority,
        "needs_human_safety_review": needs_safety,
        "keywords": matched_keywords[:6],
        "summary": summary[:300],
        "normalized_description": normalized_desc,
        "detected_language": detected_lang,
        "ai_mode": "fallback",
        "confidence_note": confidence_note,
    }


def _tokenize(text: str) -> list[str]:
    synonym_map = {
        "broken": "not_working",
        "faulty": "not_working",
        "damaged": "not_working",
        "stopped": "not_working",
        "leaking": "leak",
        "leakage": "leak",
        "dripping": "leak",
        "classroom": "room",
        "class": "room",
        "restroom": "washroom",
        "toilet": "washroom",
        "wifi": "internet",
        "wi-fi": "internet",
    }
    raw = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for tok in raw:
        if tok in STOPWORDS or len(tok) < 2:
            continue
        out.append(synonym_map.get(tok, tok))
    return out


def _cosine_similarity(counter_a: Counter, counter_b: Counter) -> float:
    if not counter_a or not counter_b:
        return 0.0
    common = set(counter_a.keys()) & set(counter_b.keys())
    dot = sum(counter_a[k] * counter_b[k] for k in common)
    mag_a = math.sqrt(sum(v * v for v in counter_a.values()))
    mag_b = math.sqrt(sum(v * v for v in counter_b.values()))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


def find_duplicate_candidates(
    db: Session,
    *,
    college_id: int,
    title: str,
    description: str,
    location_text: str = "",
    exclude_complaint_id: Optional[int] = None,
    threshold: float = 0.36,
) -> list[dict[str, Any]]:
    """Find similar complaints strictly within the same college tenant."""
    normalized_input = normalize_multilingual_text(f"{title} {description} {location_text}", "en")
    input_tokens = Counter(_tokenize(normalized_input))
    input_nums = set(re.findall(r"\b\d{1,4}\b", f"{title} {description} {location_text}"))

    q = db.query(Complaint).filter(
        Complaint.college_id == college_id,
        Complaint.status.notin_(["Closed", "Rejected"]),
    )
    if exclude_complaint_id is not None:
        q = q.filter(Complaint.id != exclude_complaint_id)

    candidates = q.order_by(Complaint.created_at.desc()).limit(150).all()
    matches: list[dict[str, Any]] = []

    for c in candidates:
        existing_text = f"{c.title} {c.normalized_description or c.description} {c.location_text}"
        existing_tokens = Counter(_tokenize(existing_text))
        sim = _cosine_similarity(input_tokens, existing_tokens)

        existing_nums = set(re.findall(r"\b\d{1,4}\b", existing_text))
        if input_nums and existing_nums and (input_nums & existing_nums):
            sim = min(1.0, sim + 0.16)

        if sim >= threshold:
            matches.append(
                {
                    "id": c.id,
                    "tracking_id": c.tracking_id,
                    "title": c.title,
                    "status": c.status,
                    "location_text": c.location_text,
                    "similarity": round(sim, 2),
                }
            )

    matches.sort(key=lambda x: x["similarity"], reverse=True)
    return matches[:5]


def generate_college_ai_report(db: Session, *, college_id: int) -> dict[str, Any]:
    """Generate an AI summary report strictly from real database records for this college."""
    complaints = db.query(Complaint).filter(Complaint.college_id == college_id).all()
    total = len(complaints)
    if total == 0:
        return {
            "ai_mode": "fallback",
            "total_complaints": 0,
            "summary": "No complaints recorded yet for this college. Reports will populate automatically from real records.",
            "top_categories": [],
            "top_buildings": [],
            "department_workload": [],
            "average_resolution_hours": None,
            "pending_count": 0,
            "critical_count": 0,
            "recommendations": ["Encourage students and faculty to report infrastructure issues via the portal."],
        }

    cat_counts = Counter(c.category for c in complaints)
    status_counts = Counter(c.status for c in complaints)
    priority_counts = Counter(c.priority for c in complaints)

    bld_map = {
        b.id: b.name for b in db.query(Building).filter(Building.college_id == college_id).all()
    }
    dept_map = {
        d.id: d.name for d in db.query(Department).filter(Department.college_id == college_id).all()
    }

    bld_counts = Counter(bld_map.get(c.building_id, "Unspecified Building") for c in complaints)
    dept_counts = Counter(dept_map.get(c.department_id, "Unassigned Department") for c in complaints)

    res_hours = []
    for c in complaints:
        if c.resolved_at and c.created_at:
            created = c.created_at if c.created_at.tzinfo else c.created_at.replace(tzinfo=timezone.utc)
            resolved = c.resolved_at if c.resolved_at.tzinfo else c.resolved_at.replace(tzinfo=timezone.utc)
            diff = (resolved - created).total_seconds() / 3600.0
            if diff >= 0:
                res_hours.append(diff)

    avg_res = round(sum(res_hours) / len(res_hours), 2) if res_hours else None
    pending_count = sum(
        1 for c in complaints if c.status in {"Submitted", "Under Review", "Assigned", "In Progress", "Reopened"}
    )
    critical_open = sum(
        1 for c in complaints if c.priority == "Critical" and c.status not in {"Resolved", "Closed", "Rejected"}
    )

    top_cat, top_cat_count = cat_counts.most_common(1)[0]
    top_bld, top_bld_count = bld_counts.most_common(1)[0]

    stats_payload = {
        "total_complaints": total,
        "pending_count": pending_count,
        "critical_open": critical_open,
        "average_resolution_hours": avg_res,
        "top_categories": [{"category": k, "count": v} for k, v in cat_counts.most_common(5)],
        "top_buildings": [{"building": k, "count": v} for k, v in bld_counts.most_common(5)],
        "department_workload": [{"department": k, "count": v} for k, v in dept_counts.most_common(8)],
        "status_breakdown": dict(status_counts),
        "priority_breakdown": dict(priority_counts),
    }

    ai_mode = "fallback"
    narrative = (
        f"Based on {total} recorded complaints, '{top_cat}' is the most frequent category ({top_cat_count} cases) "
        f"and '{top_bld}' has the highest volume ({top_bld_count} reports). "
        f"Currently {pending_count} complaints are active/pending, including {critical_open} open critical items."
        + (f" Average verified resolution time is {avg_res} hours." if avg_res is not None else "")
    )

    recommendations = []
    if critical_open > 0:
        recommendations.append(f"Prioritize {critical_open} open Critical complaint(s) for immediate human review and dispatch.")
    if top_cat_count >= 2:
        recommendations.append(f"Schedule preventive inspection for '{top_cat}' systems in '{top_bld}'.")
    if pending_count > total * 0.5 and total >= 4:
        recommendations.append("Over 50% of complaints remain unresolved; review maintenance staff workload allocation.")
    if not recommendations:
        recommendations.append("Campus maintenance backlog is balanced; continue monitoring incoming requests.")

    gemini_summary = _call_gemini_text(
        "Summarize these verified campus maintenance database metrics in 3 concise, factual sentences "
        "without inventing any numbers:\n" + json.dumps(stats_payload)
    )
    if gemini_summary:
        narrative = gemini_summary
        ai_mode = "gemini"

    return {
        "ai_mode": ai_mode,
        "summary": narrative,
        "recommendations": recommendations,
        **stats_payload,
    }


def generate_predictive_maintenance_insights(db: Session, *, college_id: int) -> dict[str, Any]:
    """Identify recurring infrastructure patterns from historical records without overclaiming."""
    complaints = (
        db.query(Complaint)
        .filter(Complaint.college_id == college_id)
        .order_by(Complaint.created_at.desc())
        .all()
    )
    bld_map = {
        b.id: b.name for b in db.query(Building).filter(Building.college_id == college_id).all()
    }

    total = len(complaints)
    if total < 5:
        return {
            "sufficient_data": False,
            "minimum_records_recommended": 5,
            "current_records": total,
            "disclaimer": (
                "Insufficient historical data for reliable predictive maintenance. "
                "Predictions are clearly separated from confirmed issues."
            ),
            "patterns": [],
        }

    pair_groups: dict[tuple[str, str], list[Complaint]] = {}
    for c in complaints:
        b_name = bld_map.get(c.building_id, c.location_text.split("-")[0].strip() or "Campus General")
        pair_groups.setdefault((b_name, c.category), []).append(c)

    patterns = []
    for (b_name, category), items in pair_groups.items():
        if len(items) >= 2:
            risk_level = "Elevated" if len(items) >= 3 else "Watch"
            patterns.append(
                {
                    "building": b_name,
                    "category": category,
                    "historical_occurrences": len(items),
                    "open_occurrences": sum(1 for i in items if i.status not in {"Resolved", "Closed", "Rejected"}),
                    "risk_level": risk_level,
                    "classification": "Statistical Recurrence Pattern (Not a confirmed failure)",
                    "suggested_action": f"Schedule preventive inspection for {category} infrastructure in {b_name}.",
                }
            )

    patterns.sort(key=lambda x: x["historical_occurrences"], reverse=True)
    return {
        "sufficient_data": True,
        "current_records": total,
        "disclaimer": (
            "Predictive indicators are derived from historical complaint recurrence patterns in your college "
            "database and must be validated by maintenance engineers."
        ),
        "patterns": patterns[:8],
    }


def answer_campus_assistant(
    db: Session,
    *,
    user: User,
    question: str,
    language: str = "en",
) -> dict[str, Any]:
    """Answer user questions strictly grounded in the user's permitted college/role data."""
    q_lower = normalize_multilingual_text(question, language).lower()

    # Build strictly permission-scoped facts
    facts: dict[str, Any] = {"role": user.role, "user_name": user.full_name}

    if user.role == "super_admin":
        from app.models import College
        facts["total_colleges"] = db.query(func.count(College.id)).scalar() or 0
        facts["active_colleges"] = db.query(func.count(College.id)).filter(College.status == "active").scalar() or 0
        facts["note"] = "Super Admin scope: aggregate platform metrics only; private college complaints are isolated."
    else:
        depts = db.query(Department).filter(Department.college_id == user.college_id).all()
        facts["departments"] = [{"name": d.name, "description": d.description} for d in depts]

        if user.role == "student":
            my_complaints = (
                db.query(Complaint)
                .filter(Complaint.college_id == user.college_id, Complaint.reporter_id == user.id)
                .order_by(Complaint.created_at.desc())
                .limit(10)
                .all()
            )
            facts["my_total_complaints"] = len(my_complaints)
            facts["my_pending_complaints"] = sum(
                1 for c in my_complaints if c.status not in {"Resolved", "Closed", "Rejected"}
            )
            facts["recent_complaints"] = [
                {"tracking_id": c.tracking_id, "title": c.title, "status": c.status, "priority": c.priority}
                for c in my_complaints[:5]
            ]
        elif user.role == "faculty":
            my_complaints = (
                db.query(Complaint)
                .filter(Complaint.college_id == user.college_id, Complaint.reporter_id == user.id)
                .all()
            )
            facts["my_total_complaints"] = len(my_complaints)
            facts["my_pending_complaints"] = sum(
                1 for c in my_complaints if c.status not in {"Resolved", "Closed", "Rejected"}
            )
            if user.department_id:
                dept_pending = (
                    db.query(func.count(Complaint.id))
                    .filter(
                        Complaint.college_id == user.college_id,
                        Complaint.department_id == user.department_id,
                        Complaint.status.notin_(["Resolved", "Closed", "Rejected"]),
                    )
                    .scalar()
                    or 0
                )
                facts["department_pending_complaints"] = dept_pending
        elif user.role == "maintenance":
            assigned = (
                db.query(Assignment, Complaint)
                .join(Complaint, Assignment.complaint_id == Complaint.id)
                .filter(
                    Assignment.college_id == user.college_id,
                    Assignment.assigned_to_id == user.id,
                )
                .all()
            )
            facts["my_assigned_tasks"] = len(assigned)
            facts["active_tasks"] = [
                {"tracking_id": c.tracking_id, "title": c.title, "assignment_status": a.status, "complaint_status": c.status}
                for a, c in assigned if a.status != "completed"
            ][:5]
        elif user.role == "college_admin":
            total = db.query(func.count(Complaint.id)).filter(Complaint.college_id == user.college_id).scalar() or 0
            pending = (
                db.query(func.count(Complaint.id))
                .filter(
                    Complaint.college_id == user.college_id,
                    Complaint.status.notin_(["Resolved", "Closed", "Rejected"]),
                )
                .scalar()
                or 0
            )
            critical = (
                db.query(func.count(Complaint.id))
                .filter(
                    Complaint.college_id == user.college_id,
                    Complaint.priority == "Critical",
                    Complaint.status.notin_(["Resolved", "Closed", "Rejected"]),
                )
                .scalar()
                or 0
            )
            facts["college_total_complaints"] = total
            facts["college_pending_complaints"] = pending
            facts["college_open_critical"] = critical

    # Try Gemini if available
    gemini_answer = _call_gemini_text(
        "You are CampusFix AI Assistant. Answer the user's question strictly using ONLY the provided "
        "authorized JSON context. Never reveal other users' or other colleges' private data.\n\n"
        f"Authorized Context:\n{json.dumps(facts, default=str)}\n\n"
        f"User Question: {question}"
    )
    if gemini_answer:
        return {"answer": gemini_answer, "ai_mode": "gemini", "context_used": facts}

    # Deterministic grounded fallback assistant
    if any(w in q_lower for w in ("how many", "pending", "status", "my complaint", "count", "task", "assigned")):
        if user.role == "college_admin":
            answer = (
                f"In your college workspace, there are {facts.get('college_total_complaints', 0)} total complaints, "
                f"{facts.get('college_pending_complaints', 0)} pending complaints, and "
                f"{facts.get('college_open_critical', 0)} open critical complaints."
            )
        elif user.role == "maintenance":
            active = facts.get("active_tasks", [])
            answer = (
                f"You have {facts.get('my_assigned_tasks', 0)} total assignment(s) and {len(active)} active task(s). "
                + (f"Top active: {active[0]['tracking_id']} ({active[0]['complaint_status']})." if active else "")
            )
        elif user.role == "super_admin":
            answer = (
                f"Platform overview: {facts.get('total_colleges', 0)} registered colleges "
                f"({facts.get('active_colleges', 0)} active). Individual complaint details remain isolated per college."
            )
        else:
            recent = facts.get("recent_complaints", [])
            recent_msg = (
                " Latest: " + ", ".join(f"{r['tracking_id']} ({r['status']})" for r in recent[:3])
                if recent
                else " You have not submitted any complaints yet."
            )
            answer = (
                f"You have {facts.get('my_total_complaints', 0)} submitted complaint(s) "
                f"with {facts.get('my_pending_complaints', 0)} currently pending.{recent_msg}"
            )
    elif any(w in q_lower for w in ("department", "who handles", "electrical", "plumbing", "wifi", "internet")):
        depts = facts.get("departments", [])
        dept_str = ", ".join(d["name"] for d in depts) if depts else "your college's configured maintenance departments"
        answer = (
            f"Your college currently has these departments: {dept_str}. "
            "Electrical problems go to Electrical & Power, water leaks go to Plumbing & Water, and Wi-Fi issues go to IT & Network."
        )
    elif any(w in q_lower for w in ("how to", "how do i", "report", "submit", "water", "leak")):
        answer = (
            "To report an issue (such as water leakage or electrical faults), go to 'Submit Complaint', "
            "select the Building, Floor/Room, describe the issue (in English, Hindi, or Marathi), and optionally attach a photo. "
            "CampusFix AI will suggest the category and priority and issue a unique Tracking ID immediately."
        )
    else:
        answer = (
            "I can help with reporting complaints, checking your permitted complaint statuses, "
            "identifying responsible campus departments, or viewing pending counts in your workspace."
        )

    return {"answer": answer, "ai_mode": "fallback", "context_used": facts}
