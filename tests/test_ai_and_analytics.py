"""Tests for AI classification, safety escalation, duplicate detection, multilingual, assistant, and analytics."""


def test_ai_features_multilingual_duplicates_and_analytics(test_env):
    client, _ = test_env

    col = client.post(
        "/api/auth/register-college",
        json={
            "college_name": "Beta Engineering College",
            "college_code": "BETA",
            "contact_email": "ops@beta.edu",
            "admin_name": "Beta Admin",
            "admin_email": "admin@beta.edu",
            "admin_password": "Password123!",
        },
    ).json()
    h_admin = {"Authorization": f"Bearer {col['access_token']}"}

    st = client.post(
        "/api/auth/register",
        json={
            "college_code": "BETA",
            "full_name": "Ananya",
            "email": "ananya@beta.edu",
            "password": "Password123!",
            "role": "student",
        },
    ).json()
    h_st = {"Authorization": f"Bearer {st['access_token']}"}

    # 1. Predictive maintenance must report insufficient data when < 5 records
    pred_low = client.get("/api/ai/predictive-maintenance", headers=h_admin).json()
    assert pred_low["sufficient_data"] is False

    # 2. Classification + Priority + Safety Escalation
    c1 = client.post(
        "/api/complaints",
        headers=h_st,
        json={
            "title": "Water leak in classroom 204",
            "description": "There is water leaking from the ceiling in classroom 204.",
            "location_text": "Classroom 204",
        },
    ).json()
    assert c1["ai_suggested_category"] == "Plumbing"
    assert c1["ai_suggested_priority"] == "High"

    c_safe = client.post(
        "/api/complaints",
        headers=h_st,
        json={
            "title": "Live wire sparking near corridor",
            "description": "Short circuit sparks and smoke coming from electrical panel.",
            "location_text": "Block B Corridor",
        },
    ).json()
    assert c_safe["priority"] == "Critical"
    assert c_safe["needs_human_safety_review"] is True

    # 3. Duplicate Detection (Room 101 fan) without deleting original student record
    c_fan1 = client.post(
        "/api/complaints",
        headers=h_st,
        json={
            "title": "Fan not working in Room 101",
            "description": "Fan not working in Room 101 since morning.",
            "location_text": "Room 101",
        },
    ).json()

    c_fan2 = client.post(
        "/api/complaints",
        headers=h_st,
        json={
            "title": "The classroom 101 ceiling fan is broken",
            "description": "The classroom 101 ceiling fan is broken and does not turn on.",
            "location_text": "Classroom 101",
        },
    ).json()
    dup_ids = [d["id"] for d in c_fan2["suggested_duplicates"]]
    assert c_fan1["id"] in dup_ids

    link_resp = client.post(
        f"/api/complaints/{c_fan2['id']}/link-duplicate",
        headers=h_admin,
        json={"duplicate_of_id": c_fan1["id"]},
    )
    assert link_resp.status_code == 200
    assert link_resp.json()["duplicate_of_id"] == c_fan1["id"]
    # Both complaints still exist!
    assert client.get(f"/api/complaints/{c_fan2['id']}", headers=h_st).status_code == 200

    # 4. Multilingual Hindi/Marathi support preserves original text and normalizes
    c_hi = client.post(
        "/api/complaints",
        headers=h_st,
        json={
            "title": "कक्षा 101 में पानी लीकेज",
            "description": "कक्षा 101 में छत से पानी टपक रहा है",
            "language": "hi",
            "location_text": "Classroom 101",
        },
    ).json()
    assert "पानी" in c_hi["description"]
    assert "water" in c_hi["normalized_description"].lower()

    # 5. AI Campus Assistant & Real DB Analytics & Predictive Maintenance (>= 5 records)
    assist = client.post(
        "/api/ai/assistant",
        headers=h_st,
        json={"question": "How many complaints are pending?"},
    )
    assert assist.status_code == 200
    assert "5" in assist.json()["answer"]

    analytics = client.get("/api/analytics/dashboard", headers=h_admin).json()
    assert analytics["summary"]["total"] == 5

    report = client.get("/api/ai/reports", headers=h_admin).json()
    assert report["total_complaints"] == 5

    pred_ok = client.get("/api/ai/predictive-maintenance", headers=h_admin).json()
    assert pred_ok["sufficient_data"] is True
