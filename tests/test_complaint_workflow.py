"""End-to-end tests for complaint lifecycle, image validation, maintenance workflow, and feedback."""

VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01"
    b"\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
)


def test_full_complaint_lifecycle_and_uploads(test_env):
    client, _ = test_env

    # Setup college + student + maintenance staff
    col = client.post(
        "/api/auth/register-college",
        json={
            "college_name": "Alpha Campus",
            "college_code": "ALPHA",
            "contact_email": "ops@alpha.edu",
            "admin_name": "Alpha Admin",
            "admin_email": "admin@alpha.edu",
            "admin_password": "Password123!",
        },
    ).json()
    h_admin = {"Authorization": f"Bearer {col['access_token']}"}

    bld = client.post(
        "/api/college/buildings",
        headers=h_admin,
        json={"name": "Main Block", "code": "MB", "floors_count": 4},
    ).json()
    loc = client.post(
        "/api/college/locations",
        headers=h_admin,
        json={"building_id": bld["id"], "floor": "2nd Floor", "room_number": "204", "room_type": "Classroom"},
    ).json()

    staff = client.post(
        "/api/college/users",
        headers=h_admin,
        json={
            "full_name": "Ramesh Technician",
            "email": "tech@alpha.edu",
            "password": "Password123!",
            "role": "maintenance",
        },
    ).json()
    h_staff = {
        "Authorization": f"Bearer {client.post('/api/auth/login', json={'email': 'tech@alpha.edu', 'password': 'Password123!'}).json()['access_token']}"
    }

    student = client.post(
        "/api/auth/register",
        json={
            "college_code": "ALPHA",
            "full_name": "Sita Student",
            "email": "sita@alpha.edu",
            "password": "Password123!",
            "role": "student",
        },
    ).json()
    h_student = {"Authorization": f"Bearer {student['access_token']}"}

    # 1. Submit complaint
    comp = client.post(
        "/api/complaints",
        headers=h_student,
        json={
            "title": "Ceiling water leakage in Classroom 204",
            "description": "There is water leaking from the ceiling in classroom 204 near the front board.",
            "building_id": bld["id"],
            "location_id": loc["id"],
        },
    )
    assert comp.status_code == 201
    cid = comp.json()["id"]
    assert comp.json()["status"] == "Submitted"
    assert comp.json()["tracking_id"].startswith("CMP-ALPHA-")

    # 2. Image upload validation: reject fake jpg magic bytes, accept valid PNG
    bad_img = client.post(
        f"/api/complaints/{cid}/images",
        headers=h_student,
        data={"image_type": "initial"},
        files={"file": ("evil.jpg", b"not-a-real-jpeg", "image/jpeg")},
    )
    assert bad_img.status_code == 400

    good_img = client.post(
        f"/api/complaints/{cid}/images",
        headers=h_student,
        data={"image_type": "initial"},
        files={"file": ("leak.png", VALID_PNG_BYTES, "image/png")},
    )
    assert good_img.status_code == 201
    img_url = good_img.json()["url"]
    assert client.get(img_url, headers=h_student).status_code == 200

    # 3. Admin reviews & moves to Under Review
    rev = client.patch(
        f"/api/complaints/{cid}/review",
        headers=h_admin,
        json={"priority": "High", "status": "Under Review", "note": "Verified leak risk"},
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "Under Review"

    # 4. Admin assigns to staff -> Assigned
    asgn = client.post(
        f"/api/complaints/{cid}/assign",
        headers=h_admin,
        json={"assigned_to_id": staff["id"], "note": "Inspect roof joint"},
    )
    assert asgn.status_code == 200
    assert asgn.json()["status"] == "Assigned"

    # 5. Maintenance rejects without reason -> 400; rejects with reason -> Under Review
    assert (
        client.post(
            f"/api/complaints/{cid}/maintenance-action",
            headers=h_staff,
            json={"action": "reject"},
        ).status_code
        == 400
    )
    rej = client.post(
        f"/api/complaints/{cid}/maintenance-action",
        headers=h_staff,
        json={"action": "reject", "reason_or_note": "Need plumbing specialist"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "Under Review"

    # Reassign, accept, log progress, upload after image, and complete
    client.post(f"/api/complaints/{cid}/assign", headers=h_admin, json={"assigned_to_id": staff["id"]})
    acc = client.post(
        f"/api/complaints/{cid}/maintenance-action",
        headers=h_staff,
        json={"action": "accept"},
    )
    assert acc.json()["status"] == "In Progress"

    prog = client.post(
        f"/api/complaints/{cid}/maintenance-action",
        headers=h_staff,
        json={"action": "progress", "reason_or_note": "Replaced faulty pipe coupling"},
    )
    assert prog.status_code == 200

    after_img = client.post(
        f"/api/complaints/{cid}/images",
        headers=h_staff,
        data={"image_type": "after"},
        files={"file": ("repaired.png", VALID_PNG_BYTES, "image/png")},
    )
    assert after_img.status_code == 201

    done = client.post(
        f"/api/complaints/{cid}/maintenance-action",
        headers=h_staff,
        json={"action": "complete", "reason_or_note": "Tested and dry"},
    )
    assert done.status_code == 200
    assert done.json()["status"] == "Resolved"

    # 6. Student submits feedback & Admin closes
    fb = client.post(
        f"/api/complaints/{cid}/feedback",
        headers=h_student,
        json={"rating": 5, "comment": "Fixed cleanly"},
    )
    assert fb.status_code == 201

    closed = client.post(
        f"/api/complaints/{cid}/verify",
        headers=h_admin,
        json={"action": "close", "note": "Verified closed"},
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "Closed"

    # 7. Reopen check
    reopened = client.post(
        f"/api/complaints/{cid}/verify",
        headers=h_student,
        json={"action": "reopen", "note": "Minor dripping returned after rain"},
    )
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "Reopened"
