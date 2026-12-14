# CampusFix AI — Database Schema Documentation

All 12 relational tables are defined in `app/models.py` with `created_at` and `updated_at` UTC timestamps and foreign-key constraints.

| # | Table | Purpose | Tenant Key |
|---|-------|---------|------------|
| 1 | `colleges` | Registered college tenants (`code`, `status`: active/pending/suspended) | `id` (PK) |
| 2 | `users` | Accounts across all 5 roles (`student`, `faculty`, `college_admin`, `maintenance`, `super_admin`) | `college_id` (nullable only for `super_admin`) |
| 3 | `departments` | College-configured maintenance/academic departments | `college_id` |
| 4 | `buildings` | Campus buildings per college | `college_id` |
| 5 | `locations` | Floors and rooms mapped to `buildings` | `college_id` |
| 6 | `complaints` | Core complaint records, unique `tracking_id`, AI suggestions, language fields, duplicate links | `college_id` |
| 7 | `complaint_images` | Initial, before, and after photo metadata (`file_path` isolated per college) | `college_id` |
| 8 | `assignments` | Maintenance staff assignments (`pending_acceptance`, `accepted`, `rejected`, `completed`) | `college_id` |
| 9 | `status_history` | Complete lifecycle transition trail (`from_status` -> `to_status`, actor, note) | `college_id` |
| 10 | `feedback` | Post-resolution 1–5 star ratings and comments (1 per complaint) | `college_id` |
| 11 | `notifications` | In-app event alerts (`is_read`, `event_type`, `channel`) | `college_id` |
| 12 | `audit_logs` | Security and governance audit trail | `college_id` (nullable for platform events) |

## Composite Indexes
- `ix_complaints_college_status` (`college_id`, `status`)
- `ix_complaints_college_priority` (`college_id`, `priority`)
- `ix_complaints_college_category` (`college_id`, `category`)
- `ix_notifications_user_read` (`user_id`, `is_read`)
