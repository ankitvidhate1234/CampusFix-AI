"""Tests for multi-college onboarding, RBAC, and strict tenant isolation."""

from app.models import User
from app.security import hash_password


def _register_college(client, code: str, name: str, admin_email: str, password: str = "StrongPass123!"):
    resp = client.post(
        "/api/auth/register-college",
        json={
            "college_name": name,
            "college_code": code,
            "city": "Pune",
            "state": "Maharashtra",
            "contact_email": f"info@{code.lower()}.edu",
            "admin_name": f"Admin {code}",
            "admin_email": admin_email,
            "admin_password": password,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_multi_tenant_isolation_and_rbac(test_env):
    client, SessionLocal = test_env

    # Register two independent colleges
    col_a = _register_college(client, "TECH1", "Tech College One", "admin1@tech1.edu")
    col_b = _register_college(client, "TECH2", "Tech College Two", "admin2@tech2.edu")
    headers_admin_a = {"Authorization": f"Bearer {col_a['access_token']}"}
    headers_admin_b = {"Authorization": f"Bearer {col_b['access_token']}"}

    # Student self-registration under College A & College B
    st_a = client.post(
        "/api/auth/register",
        json={
            "college_code": "TECH1",
            "full_name": "Student A",
            "email": "studentA@tech1.edu",
            "password": "Password123!",
            "role": "student",
        },
    )
    assert st_a.status_code == 201
    headers_st_a = {"Authorization": f"Bearer {st_a.json()['access_token']}"}

    st_b = client.post(
        "/api/auth/register",
        json={
            "college_code": "TECH2",
            "full_name": "Student B",
            "email": "studentB@tech2.edu",
            "password": "Password123!",
            "role": "student",
        },
    )
    assert st_b.status_code == 201
    headers_st_b = {"Authorization": f"Bearer {st_b.json()['access_token']}"}

    # Student cannot self-register as college_admin
    bad_role = client.post(
        "/api/auth/register",
        json={
            "college_code": "TECH1",
            "full_name": "Hacker",
            "email": "hacker@tech1.edu",
            "password": "Password123!",
            "role": "college_admin",
        },
    )
    assert bad_role.status_code == 422

    # Student A submits a complaint in College A
    cmp_a = client.post(
        "/api/complaints",
        headers=headers_st_a,
        json={
            "title": "Water leak in Lab 1",
            "description": "There is water leaking from the ceiling pipe in Lab 1.",
            "location_text": "Block A - Lab 1",
        },
    )
    assert cmp_a.status_code == 201
    cmp_a_data = cmp_a.json()

    # Student B and Admin B from College B MUST NOT see College A's complaint
    list_b_admin = client.get("/api/complaints", headers=headers_admin_b)
    assert list_b_admin.status_code == 200
    assert list_b_admin.json() == []

    get_b_by_id = client.get(f"/api/complaints/{cmp_a_data['id']}", headers=headers_admin_b)
    assert get_b_by_id.status_code == 403

    get_b_by_track = client.get(
        f"/api/complaints/track/{cmp_a_data['tracking_id']}", headers=headers_st_b
    )
    assert get_b_by_track.status_code == 404

    # College Admin A creates maintenance staff in College A; Admin B cannot assign College A staff
    staff_a = client.post(
        "/api/college/users",
        headers=headers_admin_a,
        json={
            "full_name": "Tech A Staff",
            "email": "staffA@tech1.edu",
            "password": "Password123!",
            "role": "maintenance",
        },
    )
    assert staff_a.status_code == 201
    staff_a_id = staff_a.json()["id"]

    cmp_b = client.post(
        "/api/complaints",
        headers=headers_st_b,
        json={
            "title": "Broken desk in Room 10",
            "description": "Classroom 10 wooden desk leg is broken.",
            "location_text": "Room 10",
        },
    ).json()

    cross_assign = client.post(
        f"/api/complaints/{cmp_b['id']}/assign",
        headers=headers_admin_b,
        json={"assigned_to_id": staff_a_id},
    )
    assert cross_assign.status_code == 404

    # Super Admin governance without private complaint access
    db = SessionLocal()
    sa = User(
        college_id=None,
        full_name="Super Admin",
        email="super@campusfix.test",
        password_hash=hash_password("SuperPass123!"),
        role="super_admin",
    )
    db.add(sa)
    db.commit()
    db.close()

    sa_login = client.post(
        "/api/auth/login",
        json={"email": "super@campusfix.test", "password": "SuperPass123!"},
    )
    assert sa_login.status_code == 200
    headers_sa = {"Authorization": f"Bearer {sa_login.json()['access_token']}"}

    # Super Admin cannot read private complaint list
    assert client.get("/api/complaints", headers=headers_sa).status_code == 403

    # Super Admin suspends College B -> Student B is immediately blocked
    suspend = client.patch(
        f"/api/super-admin/colleges/{col_b['user']['college_id']}/status",
        headers=headers_sa,
        json={"status": "suspended", "reason": "Verification hold"},
    )
    assert suspend.status_code == 200
    assert client.get("/api/auth/me", headers=headers_st_b).status_code == 403
