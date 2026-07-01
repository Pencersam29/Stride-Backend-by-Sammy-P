# Stride Backend — Legal & Compliance Summary
**Prepared for:** Legal Review  
**Prepared by:** Sam Pencer  
**Date:** 2026-05-22  
**System:** Stride REST API Backend (stride_backend)

---

## 1. What Stride Does

Stride is a wellness platform designed for older adults. It delivers personalized exercise and brain-training programs and connects clients with caregivers (Personal Support Workers and Lifestyle Workers) employed by care organizations. The backend is the server-side component that stores all user data, enforces access rules, and provides an API to the mobile application (Flutter) and the admin web portal (Svelte).

---

## 2. Where Data Is Stored

All personal data is stored in **Canada (AWS ca-central-1 — Montreal region)**. This is a hard architectural requirement, not a configuration option. The backend runs on PostgreSQL and is not replicated to any foreign jurisdiction. This satisfies the **data residency requirements of PIPEDA** and **Quebec Law 25 (Law 25 / Bill 64)**.

---

## 3. What Personal Data Is Collected

### 3.1 All Users
| Data | Purpose |
|------|---------|
| Full name | Account identity |
| Email address | Login credential and communications |
| Bcrypt-hashed password | Authentication (plain-text password is never stored) |
| Age confirmation flag (16+) | Regulatory age gate — mandatory at registration |
| Account status and timestamps | Account lifecycle management |
| Last login timestamp | Security and session management |
| Optional: avatar URL, biography | User profile customization |

### 3.2 Client Users (Wellness Program Participants)
In addition to the above:
| Data | Purpose |
|------|---------|
| Onboarding quiz responses | Exercise personalization (mobility, body focus areas, hobbies, goals) |
| Wellness assessment scores (brain age checkup score, sit-to-stand count) | Program customization |
| Exercise session history (Strides) | Progress tracking |
| Points breakdown (mobility, balance, cognition) | Gamification / motivation |
| Badge achievements | Progress milestones |
| Subscription status | Billing |

### 3.3 Provider Users (PSWs, Lifestyle Workers)
| Data | Purpose |
|------|---------|
| Provider role (PSW / LW / manager / admin) | Access control |
| Assignment records (which clients they serve) | Care coordination |
| Per-assignment permissions | Granular access control |

### 3.4 What Is NOT Stored
- No payment card data (handled exclusively by Stripe)
- No biometric identifiers beyond the functional health assessments above
- No GPS or location data
- No raw device data

---

## 4. Legal Basis for Data Collection

Data is collected under the following bases:

**Consent:** Users must actively confirm they are 16 or older at registration. This is enforced in code — the API rejects registrations without this confirmation. (Note: a full Terms of Service and Privacy Policy acceptance mechanism is on the roadmap — see Section 9.)

**Contractual necessity:** Profile, assignment, and session data are necessary to deliver the wellness service the user has enrolled in.

**Legitimate interest / legal obligation:** Audit logs are maintained to satisfy accountability requirements under PIPEDA and for security incident response.

---

## 5. Access Controls — Who Can See What

Stride enforces a strict role-based access control (RBAC) model at the API layer.

### 5.1 Role Hierarchy

| Role | Description | Data Access |
|------|-------------|-------------|
| **Client** | Wellness program participant | Own data only |
| **PSW / LW (caregiver)** | Personal Support Worker / Lifestyle Worker | Assigned clients only — see 5.2 |
| **Org Manager** | Care organization manager | All users within their organization |
| **Org Admin** | Care organization administrator | All users within their organization |
| **Site Admin** | Stride platform administrator | Full system access (privilege-tiered: Read-Only, Moderator, Admin, Super Admin) |
| **Family Member** | Linked family observer | Read-only view of the linked client (limited scope — see 5.2) |

### 5.2 Resident Wellness Data Access by Role

Stride collects resident **wellness data** on behalf of the facility. This data is not PHI; Stride operates as an agent of the facility where the facility is a PHIPA-regulated health information custodian (HIC). All data is characterized as resident wellness data processed on behalf of the facility.

**PSW / LW (caregiver) access — scoped to assigned clients only:**

| Data | Access |
|------|--------|
| Onboarding quiz responses | Read and write. Caregivers may view and submit responses on behalf of their assigned client. |
| Wellness assessment scores (brain age, sit-to-stand) | Read, and write when recording a new assessment. Caregivers may not delete or backdate records; timestamps are server-set. |
| Physio exercise content | Read only. Caregivers may view but not create, edit, or delete exercise content. |
| Session history, points, level/stage | Read only. |

**Family portal access — scoped to the connected client:**

| Data | Access |
|------|--------|
| Streaks and session completions | Visible |
| Level and stage progression | Visible |
| Recent activity (exercise name + date only) | Visible — completion event only, no exercise content or instructions |
| Weekly summaries | Visible |
| Onboarding quiz responses | Blocked |
| Physio exercise content | Blocked |
| Wellness assessment scores | Blocked |

All caregiver access is scoped to assigned clients only. Organizational isolation is enforced on every API endpoint.

### 5.3 Caregiver-to-Client Assignments

Caregiver assignments are managed by organization managers/admins. Each assignment carries two explicit permission flags:
- `can_modify_exercises` — whether the caregiver may adjust the client's exercise program
- `can_schedule_sessions` — whether the caregiver may schedule sessions

These flags default to `false` and must be explicitly granted. Caregiver access to wellness data (quiz responses, assessment scores, exercise content) is granted by role at the time of assignment — it is not controlled by a per-assignment permission flag.

### 5.4 Organizational Isolation

Users from Organization A cannot access data belonging to Organization B. This isolation is enforced on every API endpoint that returns user data.

---

## 6. Security Controls

### 6.1 Authentication
- Passwords are hashed using **bcrypt** (industry-standard, one-way). Plain-text passwords are never stored or logged.
- Password reset and email verification tokens are **hashed (SHA-256) before database storage**. The plain token is delivered only via email to the account holder. An attacker with read access to the database cannot use these tokens.
- Tokens expire: password reset tokens expire after **1 hour**.
- Authentication uses **JWT (JSON Web Tokens)**. Access tokens are short-lived; refresh tokens are separate.

### 6.2 Transport Security
- Security headers are applied to all API responses, including:
  - `Strict-Transport-Security` (HSTS — enforces HTTPS)
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `X-XSS-Protection`
  - `Referrer-Policy: strict-origin-when-cross-origin`
  - `Permissions-Policy` (blocks access to camera, microphone, geolocation)
- Production deployment must terminate TLS at the load balancer or reverse proxy (Nginx/AWS ALB). The application enforces HSTS in its headers.

### 6.3 Rate Limiting
- Registration: 10 requests/minute per IP
- Login: 20 requests/minute per IP
- Admin login: 10 requests/minute per IP
- Password reset requests: 5 requests/minute per IP (brute-force mitigation)

### 6.4 SQL Injection Prevention
All database queries use SQLAlchemy ORM with parameterized statements. No raw SQL string construction.

---

## 7. Audit Logging

Every significant action in the system is recorded to an immutable audit log (`audit_logs` table). Each log entry captures:

| Field | Content |
|-------|---------|
| `actor_id` | UUID of the user or admin who performed the action |
| `actor_type` | USER or ADMIN |
| `action` | What was done (e.g., `login`, `create_assignment`, `change_password`) |
| `resource_type` | What was acted upon (e.g., `user`, `assignment`) |
| `resource_id` | UUID of the specific record |
| `details` | Contextual JSON (e.g., client_id and provider_id for assignment events) |
| `ip_address` | IP address of the requester |
| `created_at` | UTC timestamp |

**Logged events include:** registration, login (user and admin), password change, password reset completion, profile updates, assignment creation/modification/deletion, family link creation, data export requests, data deletion requests, admin hard-delete of user data.

---

## 8. PIPEDA Compliance (Personal Information Protection and Electronic Documents Act)

### 8.1 Right of Access (PIPEDA Principle 9)
Users may submit a data access request via `POST /privacy/access-request`. The request is logged, tracked, and fulfilled by the Stride privacy officer. Users can only request access to their own data.

### 8.2 Right to Erasure (PIPEDA Principle 5 — Limiting Use)
Users may submit a deletion request via `POST /privacy/deletion-request`. Upon completion, the site admin executes `DELETE /privacy/delete/{user_id}`, which:
- Nullifies all identifying fields (email replaced with `deleted_{id}@deleted.invalid`, name replaced with `[Deleted]`)
- Cascades to delete associated records (quiz results, session history, badges)
- Writes a final audit log entry recording the erasure

### 8.3 Data Export (Portability)
Site admins can export a complete structured data package for any user via `GET /privacy/export/{user_id}`, including profile, quiz responses, session history, badges, assignments, and all prior data requests. This satisfies the right to access in a portable format.

### 8.4 Accountability
Audit logs provide a complete trail of who accessed, modified, or deleted personal information and when.

---

## 9. Outstanding Compliance Items (Roadmap)

The following controls are **not yet implemented** and should be addressed before the platform processes personal data at scale. These represent known gaps:

| Item | Risk | Description |
|------|------|-------------|
| **Terms of Service / Privacy Policy acceptance** | High | Users currently confirm age but do not explicitly accept a Privacy Policy at registration. A consent checkbox (with version tracking) is required under PIPEDA and Quebec Law 25. |
| **Automated data deletion fulfillment** | Medium | Deletion requests currently require manual action by the privacy officer. Automated fulfillment within a tracked 30-day SLA is required. |
| **Client consent for family member access** | High | Family member accounts can currently be linked to a client by an org manager without explicit client consent or notification. A client-facing approval or notification mechanism must be added. |
| **Data retention schedule** | Medium | No documented policy exists for how long specific data categories are retained before purging. A formal retention schedule is required. |
| **Database encryption at rest** | High | Application-level controls are in place, but database-level encryption at rest (AWS RDS encrypted volumes) must be confirmed and documented with key rotation procedures. |
| **Email delivery for tokens** | High | Email verification and password reset tokens are currently generated but not sent via email (delivery system not yet wired). Until this is live, token-based account flows cannot be used in production. |
| **HIPAA applicability assessment** | High | If Stride is marketed to U.S.-based healthcare organizations or serves U.S. residents covered by HIPAA, a formal HIPAA gap analysis and Business Associate Agreements with AWS and any other subprocessors will be required. Current controls satisfy PIPEDA; HIPAA requires additional safeguards. |

---

## 10. Third-Party Data Processors

| Processor | Data Shared | Purpose |
|-----------|-------------|---------|
| **AWS (ca-central-1)** | All data (hosting) | Infrastructure and database hosting in Canada |
| **Stripe** | Subscription events only (no card data) | Payment processing via webhook; Stride receives only subscription status updates |

No other third-party services currently receive personal data.

---

## 11. Summary Statement for Legal Counsel

The Stride backend is architected with Canadian data residency and PIPEDA compliance as foundational requirements. Personal data never leaves Canada. Stride processes resident wellness data on behalf of facilities; it does not act as a health information custodian under PHIPA. Access to wellness data is role-scoped at the API layer and cannot be bypassed via normal API use. Passwords and security tokens are cryptographically hashed before storage. Comprehensive audit logging tracks all access to and modification of personal data. PIPEDA data subject rights (access, deletion, portability) are implemented as live API endpoints.

The platform is not yet in production. Before launch, the items in Section 9 — particularly Privacy Policy consent collection, email delivery, client consent for family access, and the HIPAA applicability assessment — should be resolved and documented.

---

*This document reflects the state of the system as of 2026-05-22. It is intended to support legal review and does not constitute legal advice.*
