"""Create the mock clinic's data: python -m clinicflow_api.seed

SYNTHETIC people only. Safe to run again: existing records are left as they are.
"""

import sys
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from clinicflow_api.auth.models import Role, StaffUser
from clinicflow_api.auth.service import BCRYPT_MAX_BYTES, hash_password
from clinicflow_api.core.config import get_settings
from clinicflow_api.db import get_engine
from clinicflow_api.patients.models import Patient

STAFF = [
    ("morgan.ellis@maplegrove.example.com", "Morgan Ellis", Role.ADMIN),
    ("aisha.rahman@maplegrove.example.com", "Dr. Aisha Rahman", Role.DOCTOR),
    ("tom.becker@maplegrove.example.com", "Dr. Tom Becker", Role.DOCTOR),
    ("lucia.moreno@maplegrove.example.com", "Dr. Lucia Moreno", Role.DOCTOR),
    ("priya.nolan@maplegrove.example.com", "Priya Nolan", Role.RECEPTIONIST),
    ("jamie.ortega@maplegrove.example.com", "Jamie Ortega", Role.RECEPTIONIST),
]

# Fictional people; 555-01xx numbers are reserved for fiction.
PATIENTS = [
    ("Odalys", "Fenwick", date(1984, 3, 12), "+13125550101"),
    ("Bram", "Castellan", date(1957, 11, 2), "+13125550102"),
    ("Imogen", "Thackeray", date(1991, 7, 25), "+13125550103"),
    ("Rufus", "Okonjo", date(2016, 5, 9), "+13125550104"),
    ("Saskia", "Vandermeer", date(1978, 1, 30), "+13125550105"),
    ("Dimitri", "Halloran", date(1949, 9, 17), "+13125550106"),
    ("Priscilla", "Nakamori", date(2002, 12, 4), "+13125550107"),
    ("Caspian", "Whitlock", date(2019, 8, 21), "+13125550108"),
    ("Leocadia", "Brandt", date(1966, 4, 6), "+13125550109"),
    ("Torvald", "Quispe", date(1995, 10, 14), "+13125550110"),
    ("Marisol", "Ashdown", date(1988, 2, 28), "+13125550111"),
    ("Ephraim", "Lindgren", date(1939, 6, 11), "+13125550112"),
    ("Yevgenia", "Porter-Diaz", date(1973, 12, 19), "+13125550113"),
    ("Alaric", "Mbeki", date(2010, 3, 3), "+13125550114"),
    ("Clementine", "Zhao", date(1999, 9, 8), "+13125550115"),
    ("Gideon", "Farrow", date(1961, 7, 1), "+13125550116"),
    ("Ottoline", "Reyes", date(2013, 1, 16), "+13125550117"),
    ("Lazlo", "Pemberton", date(1980, 5, 27), "+13125550118"),
    ("Anneliese", "Kowalczyk", date(1954, 8, 13), "+13125550119"),
    ("Thaddeus", "Iyer", date(1993, 11, 22), "+13125550120"),
]


def seed_patients(db: Session) -> None:
    query = select(Patient.first_name, Patient.last_name, Patient.date_of_birth)
    existing = {tuple(row) for row in db.execute(query)}
    db.add_all(
        Patient(first_name=first, last_name=last, date_of_birth=born, phone=phone)
        for first, last, born, phone in PATIENTS
        if (first, last, born) not in existing
    )
    db.commit()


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
        seed_patients(db)


if __name__ == "__main__":
    main()
