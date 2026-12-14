# CampusFix AI — System Architecture

## 1. High-Level Architecture
CampusFix AI follows a clean three-tier modular architecture:

1. **Client Layer (`frontend/`)**
   - Responsive HTML5/CSS3/ES6 Single-Page SaaS App + PWA (`manifest.json`, `sw.js`).
   - Chart.js real-time analytics visualizations.
   - Authenticated media retrieval (`fetch` + `Authorization: Bearer` -> `URL.createObjectURL`) so uploaded images obey tenant isolation.

2. **Application & Security Layer (`app/`)**
   - **FastAPI** REST API with Pydantic v2 schema validation.
   - **Security (`app/security.py`, `app/dependencies.py`)**:
     - PBKDF2-HMAC-SHA256 password hashing (310,000 iterations, random 16-byte salt, constant-time verification).
     - HS256 JWT tokens carrying `sub`, `role`, and `college_id`.
     - `require_roles(...)` RBAC dependency and `assert_same_college(...)` tenant guard.
   - **Service Layer (`app/services/`)**:
     - `ai_service.py`: Modular Gemini REST integration with transparent local NLP fallback.
     - `storage_service.py`: Extension, MIME, byte-size, and magic-header validation for uploads.
     - `notification_service.py`: In-app notification persistence with extensible external channel hook.
     - `audit_service.py`: Immutable administrative & security audit logging.

3. **Persistence Layer (`app/database.py`, `app/models.py`)**
   - SQLAlchemy 2.0 ORM supporting SQLite locally (with `PRAGMA foreign_keys=ON`) and PostgreSQL in production via `DATABASE_URL`.

## 2. Multi-Tenant Data Isolation Model
- Every college-owned entity (`users`, `departments`, `buildings`, `locations`, `complaints`, `complaint_images`, `assignments`, `status_history`, `feedback`, `notifications`) stores `college_id`.
- Every API query filters by `current_user.college_id` derived from the verified JWT + DB user lookup (never trusting a client-supplied `college_id`).
- Platform `super_admin` has `college_id = NULL` and is blocked by `assert_same_college` from reading private college complaint records.
