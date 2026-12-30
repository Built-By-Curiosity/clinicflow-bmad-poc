"""Create the mock clinic's data: python -m clinicflow_api.seed

SYNTHETIC people only. Safe to run again: it adds what is missing and changes nothing else.
"""

import sys
from datetime import date, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from clinicflow_api.auth.models import Role, StaffUser
from clinicflow_api.auth.service import BCRYPT_MAX_BYTES, hash_password
from clinicflow_api.availability.models import WeeklyHours
from clinicflow_api.core.config import get_settings
from clinicflow_api.db import get_engine
from clinicflow_api.patients.models import Intake, Patient

STAFF = [
    ("morgan.ellis@maplegrove.example.com", "Morgan Ellis", Role.ADMIN),
    ("aisha.rahman@maplegrove.example.com", "Dr. Aisha Rahman", Role.DOCTOR),
    ("tom.becker@maplegrove.example.com", "Dr. Tom Becker", Role.DOCTOR),
    ("lucia.moreno@maplegrove.example.com", "Dr. Lucia Moreno", Role.DOCTOR),
    ("priya.nolan@maplegrove.example.com", "Priya Nolan", Role.RECEPTIONIST),
    ("jamie.ortega@maplegrove.example.com", "Jamie Ortega", Role.RECEPTIONIST),
]

# Mon-Fri 08:00-17:00 and Sat 09:00-13:00, as (weekday, start, end); Monday is 0.
OPENING_HOURS = [
    *((weekday, time(8), time(17)) for weekday in range(5)),
    (5, time(9), time(13)),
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

# Email, reason for visit, allergies and emergency contact of each patient above, in order.
INTAKES = [
    ("odalys.fenwick@example.com", "Yearly check-up", "penicillin", "Corwin Fenwick"),
    (None, "Knee pain on stairs", "none known", "Hestia Castellan"),
    ("imogen.thackeray@example.com", "Travel vaccines", "peanuts", "Barnaby Thackeray"),
    (None, "Sports clearance for school", "none known", "Adaeze Okonjo"),
    ("saskia.vandermeer@example.com", "Migraine follow-up", "latex", "Joost Vandermeer"),
    (None, "Blood pressure review", "sulfa drugs", "Ludmila Halloran"),
    ("priscilla.nakamori@example.com", "Skin rash on arm", "none known", "Kenji Nakamori"),
    (None, "Earache since weekend", "none known", "Marigold Whitlock"),
    ("leocadia.brandt@example.com", "Lower back pain", "aspirin", "Anselm Brandt"),
    ("torvald.quispe@example.com", "New job medical", "none known", "Illari Quispe"),
    ("marisol.ashdown@example.com", "Lingering cough", "shellfish", "Percival Ashdown"),
    (None, "Hearing check", "none known", "Solveig Lindgren"),
    ("yevgenia.porterdiaz@example.com", "Thyroid follow-up", "iodine", "Mateo Porter-Diaz"),
    (None, "Sprained ankle", "bee stings", "Thandiwe Mbeki"),
    ("clementine.zhao@example.com", "Trouble sleeping", "none known", "Weilin Zhao"),
    (None, "Shoulder stiffness", "codeine", "Philippa Farrow"),
    (None, "Growth check", "eggs", "Octavio Reyes"),
    ("lazlo.pemberton@example.com", "Heartburn after meals", "none known", "Ilona Pemberton"),
    (None, "Repeat dizziness", "ibuprofen", "Casimir Kowalczyk"),
    ("thaddeus.iyer@example.com", "Mole to look at", "none known", "Meenakshi Iyer"),
]
CONTACT_PHONES = [f"+131255501{number}" for number in range(21, 41)]


def seed_patients(db: Session) -> None:
    for (first, last, born, phone), (email, reason, allergies, contact), contact_phone in zip(
        PATIENTS, INTAKES, CONTACT_PHONES, strict=True
    ):
        same_person = (
            Patient.first_name == first,
            Patient.last_name == last,
            Patient.date_of_birth == born,
        )
        patient = db.scalars(select(Patient).where(*same_person).order_by(Patient.id)).first()
        if patient is None:
            patient = Patient(first_name=first, last_name=last, date_of_birth=born, phone=phone)
            db.add(patient)
            db.flush()
        # Patients seeded before CLIN-6 have no intake yet.
        if db.scalar(select(Intake.id).where(Intake.patient_id == patient.id)) is None:
            patient.email = patient.email or email
            db.add(
                Intake(
                    patient_id=patient.id,
                    reason_for_visit=reason,
                    allergies=allergies,
                    emergency_contact_name=contact,
                    emergency_contact_phone=contact_phone,
                )
            )
    db.commit()


def seed_staff(db: Session, password: str) -> None:
    existing = set(db.scalars(select(StaffUser.email)))
    created = [
        StaffUser(email=email, name=name, role=role, password_hash=hash_password(password))
        for email, name, role in STAFF
        if email not in existing
    ]
    db.add_all(created)
    db.flush()
    # Only together with the account: a doctor without hours may have removed them on purpose.
    db.add_all(
        WeeklyHours(doctor_id=staff.id, weekday=weekday, start_time=start, end_time=end)
        for staff in created
        if staff.role == Role.DOCTOR
        for weekday, start, end in OPENING_HOURS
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
