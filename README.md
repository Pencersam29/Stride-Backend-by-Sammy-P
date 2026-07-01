# Stride Backend API

FastAPI + PostgreSQL REST API for the Stride wellness platform.

**Data residency:** All data is stored in AWS Montreal (ca-central-1) under PIPEDA and Quebec Law 25.

## Stack

- Python 3.11+
- FastAPI
- PostgreSQL
- SQLAlchemy 2 + Alembic
- JWT auth (python-jose + passlib/bcrypt)
- Rate limiting (slowapi)

## Local Setup

### 1. Prerequisites

- Python 3.11+
- PostgreSQL 15+

### 2. Create a virtual environment

```bash
cd stride_backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env — set DATABASE_URL and JWT_SECRET_KEY at minimum
```

### 4. Create the database

```bash
createdb stride_db
```

### 5. Run migrations

```bash
alembic upgrade head
```

This creates all tables and seeds:
- 10 stages (Turtle → Eagle)
- 100 levels (5 strides each)
- 8 badge definitions

### 6. Seed the first super-admin

```bash
python scripts/seed_admin.py
```

### 7. Start the server

```bash
uvicorn app.main:app --reload --port 8000
```

API docs available at: http://localhost:8000/docs

---

## Role System

| Role | Type | Privileges |
|------|------|-----------|
| Site Admin (privilege 0) | admin | Full system access |
| Site Admin (privilege 1-3) | admin | Scoped admin access |
| Org Admin | provider (role: admin) | Manage own org |
| Manager | provider (role: manager) | Manage division |
| PSW/LW | provider (role: psw/lw) | View assigned clients |
| Client | client | Complete strides, view own data |
| Family Member | client (user_type: family_member) | Read-only client activity |

---

## Key Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | /auth/register | Register (client) |
| POST | /auth/login | Login (user) |
| POST | /auth/admin/login | Login (site admin) |
| POST | /strides | Complete a Stride session |
| GET | /strides/progress | Get my progress |
| GET | /leaderboard | Global leaderboard |
| GET | /leaderboard/org/{id} | Org leaderboard |
| GET | /dashboard/org/{id}/stats | Org engagement stats |
| GET | /dashboard/clients/{id}/activity | Client activity |
| POST | /privacy/access-request | PIPEDA access request |
| POST | /privacy/deletion-request | PIPEDA deletion request |
| GET | /privacy/export/{user_id} | Export all user data (admin) |
| DELETE | /privacy/delete/{user_id} | Hard-delete user (admin) |
| POST | /webhooks/stripe | Stripe subscription events |

Full docs: http://localhost:8000/docs

---

## AWS Deployment (ca-central-1)

1. Provision RDS PostgreSQL in ca-central-1
2. Deploy app on ECS Fargate or EC2 in ca-central-1
3. Set `DATABASE_URL` to the RDS endpoint
4. Set `JWT_SECRET_KEY` to a securely generated secret
5. Set `STRIPE_WEBHOOK_SECRET` from Stripe dashboard
6. Run `alembic upgrade head` via a migration task before deploying the app

All data must remain within ca-central-1 — do not replicate to other regions.

---

## Compliance Notes (PIPEDA / Quebec Law 25)

- Data export within 30 days: `GET /privacy/export/{user_id}`
- Data deletion within 30 days: `DELETE /privacy/delete/{user_id}`
- Audit log written on every write operation and sensitive data access
- Quiz results are never exposed to PSW/LW roles or family members
- Age gate enforced at registration (`age_confirmed: true` required, declares 16+)
- No clinical records, diagnoses, or prescriptions are stored
- B2B resident data is owned by the facility — `organization_id` on every user record establishes this boundary
