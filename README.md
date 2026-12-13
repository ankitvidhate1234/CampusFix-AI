# CampusFix AI
### *One Platform. Every Campus. Smarter Solutions.*
**Tagline:** Report. Track. Resolve. Improve.

CampusFix AI is a universal, multi-tenant, AI-powered smart campus management platform designed for the **Open Innovation Challenge**. It enables any college or university to register an independent digital campus workspace where students, faculty, college administrators, and maintenance teams report, triage, track, and resolve campus infrastructure complaints end to end.

---

## Key Highlights

- **Universal Multi-College SaaS Architecture:** Any college can onboard independently with its own departments, buildings, floors, rooms, users, and complaints. Strict backend tenant isolation (`college_id`) prevents cross-college data access.
- **Five Role-Based Experiences:**
  - **Student:** Submit complaints with photos, track via unique Tracking ID (`CMP-CODE-0001`), receive notifications, reopen or rate resolved issues.
  - **Faculty:** Report classroom/lab issues, monitor personal & departmental complaints, view permitted reports.
  - **College Administrator:** Review AI suggestions, assign/escalate complaints, manage departments/buildings/rooms/users, inspect analytics & audit logs.
  - **Maintenance Staff:** Accept or reject assignments with reasons, log progress notes, upload before/after repair photos, mark tasks completed.
  - **Platform Super Admin:** Approve, activate, or suspend college workspaces and view aggregate platform health without exposing private complaint text.
- **Practical AI Integration (Gemini API + Local Fallback):**
  - **Smart Classification:** Suggests category, responsible department, keywords, and concise summary.
  - **Intelligent Priority & Safety Escalation:** Recommends `Critical` / `High` / `Medium` / `Low` and flags fire/electrical/structural hazards for immediate human review.
  - **Duplicate Detection:** Surfaces similar open complaints in the same college without deleting student records; admins can link related complaints.
  - **AI Campus Assistant:** Answers questions strictly from the logged-in user's permitted college & role database records.
  - **AI Reports & Predictive Maintenance:** Summarizes real DB records and identifies statistical recurrence patterns while honestly distinguishing sparse data from confirmed failures.
  - **Multilingual Intake:** Supports **English**, **Hindi (हिन्दी)**, and **Marathi (मराठी)**, preserving original text alongside an English-normalized version.
- **Security & PWA:** PBKDF2-SHA256 password hashing, JWT Bearer authentication, magic-byte image validation, tenant-authenticated image serving, audit logging, and Progressive Web App support (`manifest.json`, `sw.js`).

---

## Quick Start (Local Development)

### 1. Create Virtual Environment & Install Dependencies
```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env`:
```bash
copy .env.example .env
```
Key environment variables:
- `SECRET_KEY`: Strong random secret for JWT signing.
- `DATABASE_URL`: Defaults to local SQLite (`sqlite:///./campusfix.db`). For PostgreSQL production, set e.g. `postgresql+psycopg://user:password@localhost:5432/campusfix`.
- `GEMINI_API_KEY`: Optional Google Gemini API key. When omitted, CampusFix AI runs in transparent **Local Heuristic Fallback Mode** (`ai_mode: "fallback"`).
- `DEMO_MODE`: Set `true` to auto-seed two sample colleges on first startup. Set `false` in production.

### 3. Run the Application
```bash
uvicorn app.main:app --reload
```
Open **http://127.0.0.1:8000** in your browser (OpenAPI docs at **http://127.0.0.1:8000/docs**).

---

## Demo Mode Walkthrough (Multi-College Isolation)

When `DEMO_MODE=true` on a fresh database, two isolated colleges are seeded automatically:
1. **Horizon Institute of Technology** (`HIT01`)
2. **Sahyadri College of Engineering** (`SCE02`)

Default demo password (configurable via `DEMO_PASSWORD` in `.env`, local dev default `CampusDemo#2026`):
- **College A Student:** `student@horizon.edu.demo`
- **College A Faculty:** `faculty@horizon.edu.demo`
- **College A Maintenance:** `maintenance@horizon.edu.demo`
- **College A Admin:** `admin@horizon.edu.demo`
- **College B Student:** `student@sahyadri.edu.demo`
- **College B Admin:** `admin@sahyadri.edu.demo`
- **Platform Super Admin:** `platform.admin@campusfix.demo` (or `SUPER_ADMIN_EMAIL` / `SUPER_ADMIN_PASSWORD` in `.env`)

**Demonstrating Tenant Isolation:**
- Log in as `admin@horizon.edu.demo` (`HIT01`) — you see `CMP-HIT01-*` complaints (including Room 101 duplicate candidates, Lab 302 critical electrical hazard, and a Hindi hostel complaint).
- Log in as `admin@sahyadri.edu.demo` (`SCE02`) — you only see `CMP-SCE02-0001`. Attempting to query any `HIT01` tracking ID or complaint ID returns `403`/`404`.

---

## Automated Tests

Run the pytest suite covering multi-tenant isolation, RBAC, full complaint lifecycle, upload validation, AI triage, duplicates, multilingual normalization, and analytics:
```bash
pytest -v
```

---

## Documentation Index

- [System Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Reference](docs/API_DOCS.md)

---

## Known Limitations & Future Scope

- **Known Limitations:**
  - Local fallback AI uses deterministic keyword/cosine-similarity NLP rather than deep semantic embeddings when `GEMINI_API_KEY` is not set.
  - Uploaded images are stored on the local filesystem (`uploads/`) by default rather than cloud object storage.
  - Notifications currently deliver in-app; email/push adapters are stubbed in `app/services/notification_service.py`.
- **Future Scope:**
  - SMTP / WebPush / WhatsApp notification dispatchers.
  - S3 / GCS object storage adapter for complaint evidence photos.
  - QR-code room stickers linking directly to pre-filled complaint forms.
  - Vector embeddings (`pgvector`) for large-scale semantic duplicate search and SLA breach auto-escalation timers.
