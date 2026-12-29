"""Create the mock clinic's data: python -m clinicflow_api.seed

SYNTHETIC people only. Safe to run again: existing accounts are left as they are.
"""

import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from clinicflow_api.auth.models import Role, StaffUser
from clinicflow_api.auth.service import BCRYPT_MAX_BYTES, hash_password
from clinicflow_api.core.config import get_settings
from clinicflow_api.db import get_engine

STAFF = [
    ("morgan.ellis@maplegrove.example.com", "Morgan Ellis", Role.ADMIN),
    ("aisha.rahman@maplegrove.example.com", "Dr. Aisha Rahman", Role.DOCTOR),
    ("tom.becker@maplegrove.example.com", "Dr. Tom Becker", Role.DOCTOR),
    ("lucia.moreno@maplegrove.example.com", "Dr. Lucia Moreno", Role.DOCTOR),
    ("priya.nolan@maplegrove.example.com", "Priya Nolan", Role.RECEPTIONIST),
    ("jamie.ortega@maplegrove.example.com", "Jamie Ortega", Role.RECEPTIONIST),
]


def seed_staff(db: Session, password: str) -> None:
    existing = set(db.scalars(select(StaffUser.email)))
    db.add_all(
        StaffUser(email=email, name=name, role=role, password_hash=hash_password(password))
        for email, name, role in STAFF
        if email not in existing
    )
    db.commit()


def main() -> None:
    password = get_settings().seed_staff_password
    if not password:
        sys.exit("Set SEED_STAFF_PASSWORD in .env before seeding")
    if len(password.encode()) > BCRYPT_MAX_BYTES:
        sys.exit(f"SEED_STAFF_PASSWORD must be at most {BCRYPT_MAX_BYTES} bytes")
    with Session(get_engine()) as db:
        seed_staff(db, password)


if __name__ == "__main__":
    main()
