# CampusFix AI — API Documentation

Interactive OpenAPI/Swagger documentation is served automatically at `/docs` when running the server.

## Authentication & Onboarding
- `POST /api/auth/register-college` — Register a new college tenant, default departments, and initial College Admin.
- `POST /api/auth/register` — Self-register a `student` or `faculty` under an active `college_code`.
- `POST /api/auth/login` — Authenticate and receive Bearer JWT token.
- `GET /api/auth/me` | `PATCH /api/auth/me` — View or update profile (`full_name`, `phone`, `preferred_language`, `department_id`).
- `POST /api/auth/change-password` — Update user password.

## College Setup & Administration
- `GET /api/colleges/public` | `GET /api/colleges/lookup/{college_code}` — Public active college lookup for registration.
- `GET /api/college/me` | `PATCH /api/college/me` — View/update college workspace metadata.
- `GET/POST/DELETE /api/college/departments` — Manage college departments.
- `GET/POST/DELETE /api/college/buildings` — Manage campus buildings.
- `GET/POST/DELETE /api/college/locations` — Manage floors and rooms.
- `GET/POST/PATCH /api/college/users` — Manage college users and maintenance staff.
- `GET /api/college/maintenance-staff` — List active maintenance technicians in the college.
- `GET /api/college/audit-logs` — View college audit trail.

## Complaint Management Workflow
- `POST /api/complaints` — Submit complaint + run AI triage & duplicate scan.
- `GET /api/complaints` — List role- and college-scoped complaints (`status_filter`, `priority`, `category`, `search`).
- `GET /api/complaints/track/{tracking_id}` — Lookup complaint by unique tracking ID within user's college.
- `GET /api/complaints/{complaint_id}` — Detailed complaint view with history, images, assignments, duplicates, feedback.
- `POST /api/complaints/{complaint_id}/images` — Upload `initial`, `before`, or `after` image (validated JPG/PNG/WEBP).
- `GET /api/complaints/images/{image_id}` — Tenant-authenticated image download.
- `PATCH /api/complaints/{complaint_id}/review` — Admin approves/modifies AI category, priority, department, or rejects.
- `POST /api/complaints/{complaint_id}/assign` — Admin assigns complaint to same-college maintenance staff.
- `POST /api/complaints/{complaint_id}/escalate` — Admin escalates urgent complaint.
- `POST /api/complaints/{complaint_id}/link-duplicate` — Admin links related complaint without deleting records.
- `POST /api/complaints/{complaint_id}/maintenance-action` — Maintenance `accept`, `reject`, `progress`, or `complete`.
- `POST /api/complaints/{complaint_id}/verify` — `verify_resolve`, `close`, or `reopen`.
- `POST /api/complaints/{complaint_id}/feedback` — Reporter submits 1–5 star rating and comment.

## AI, Analytics & Notifications
- `POST /api/ai/analyze-preview` — Live AI preview (classification, priority, multilingual normalization, duplicates).
- `POST /api/ai/assistant` — Role- & college-scoped AI Campus Assistant.
- `GET /api/ai/reports` — AI narrative & statistics report grounded in real DB records.
- `GET /api/ai/predictive-maintenance` — Statistical recurrence patterns (explicitly distinguished from confirmed failures).
- `GET /api/analytics/dashboard` — Real-time status, category, department, building, monthly trend, and staff workload metrics.
- `GET /api/notifications` | `PATCH /api/notifications/{id}/read` | `POST /api/notifications/read-all`.

## Platform Super Admin
- `GET /api/super-admin/overview` — Aggregate college/user/complaint counts.
- `GET /api/super-admin/colleges` — Registered colleges metadata.
- `PATCH /api/super-admin/colleges/{college_id}/status` — Set `pending`, `active`, or `suspended`.
- `GET /api/super-admin/audit-logs` — Platform governance audit logs.
