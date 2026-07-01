"""
Run once after migrations to create the first super-admin account.
Usage: DATABASE_URL=... python scripts/seed_admin.py
"""
import os
import sys
import uuid
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

from app.database import SessionLocal
from app.models.admin import Admin, AdminPrivilege
from app.services.auth import hash_password
from app.config import settings


def main():
    email = settings.BOOTSTRAP_ADMIN_EMAIL
    password = settings.BOOTSTRAP_ADMIN_PASSWORD

    if not email or not password:
        print("Set BOOTSTRAP_ADMIN_EMAIL and BOOTSTRAP_ADMIN_PASSWORD in .env")
        sys.exit(1)

    db = SessionLocal()
    try:
        existing = db.query(Admin).filter(Admin.email == email.lower()).first()
        if existing:
            print(f"Admin {email} already exists (id={existing.id})")
            return

        admin = Admin(
            email=email.lower(),
            password_hash=hash_password(password),
            name="Sam Pencer",
            privilege=AdminPrivilege.SUPER_ADMIN,
        )
        db.add(admin)
        db.commit()
        print(f"Super admin created: {email} (id={admin.id})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
