import re
from collections import Counter
from collections.abc import Callable

import pytest
from conftest import STAFF_PASSWORD
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from clinicflow_api import seed
from clinicflow_api.auth.models import StaffUser
from clinicflow_api.availability.models import WeeklyHours
from clinicflow_api.core.config import load_settings
from clinicflow_api.patients.models import Intake, Patient


@pytest.mark.db
def test_req_08_and_inv_9_seeding_twice_gives_6_staff_with_bcrypt_hashes(
    db_session: Session,
) -> None:
    seed.seed_staff(db_session, STAFF_PASSWORD)
    first = db_session.scalars(select(StaffUser)).all()
    before = {s.email: s.password_hash for s in first}
    seed.seed_staff(db_session, "a-different-password")

    rows = db_session.execute(text("SELECT email, role, password_hash FROM staff_users")).all()
    assert Counter(r.role for r in rows) == {"ADMIN": 1, "DOCTOR": 3, "RECEPTIONIST": 2}
    assert {r.email: r.password_hash for r in rows} == before  # existing accounts untouched
    assert all(re.fullmatch(r"\$2b\$12\$[./A-Za-z0-9]{53}", r.password_hash) for r in rows)


@pytest.mark.db
def test_seeded_receptionist_can_log_in(api: TestClient, db_session: Session) -> None:
    seed.seed_staff(db_session, STAFF_PASSWORD)
    email = next(email for email, _, role in seed.STAFF if role == "RECEPTIONIST")
    res = api.post("/auth/login", json={"email": email, "password": STAFF_PASSWORD})
    assert res.status_code == 200
    assert res.json()["staff"]["role"] == "RECEPTIONIST"


@pytest.mark.parametrize("password", ["", "x" * 73])
def test_seed_without_a_usable_password_stops_with_a_clear_message(
    monkeypatch: pytest.MonkeyPatch, password: str
) -> None:
    settings = load_settings(SEED_STAFF_PASSWORD=password)
    monkeypatch.setattr(seed, "get_settings", lambda: settings)
    with pytest.raises(SystemExit, match="SEED_STAFF_PASSWORD"):
        seed.main()


@pytest.mark.db
def test_req_12_and_inv_10_seeding_twice_gives_the_20_fictional_patients(
    db_session: Session,
) -> None:
    for _ in range(2):
        seed.seed_patients(db_session)
    rows = db_session.scalars(select(Patient)).all()
    stored = [(p.first_name, p.last_name, p.date_of_birth, p.phone) for p in rows]
    assert len(stored) == 20
    assert sorted(stored) == sorted(seed.PATIENTS)
    assert all(re.fullmatch(r"\+1\d{3}55501\d{2}", p.phone) for p in rows)  # fiction-only numbers
    intakes = db_session.scalars(select(Intake)).all()
    assert {i.patient_id for i in intakes} == {p.id for p in rows}
    assert len(intakes) == 20


@pytest.mark.db
def test_seeding_adds_intake_to_patients_from_before_and_keeps_their_data(
    db_session: Session, make_patient: Callable[[int], Patient]
) -> None:
    patient = make_patient(0)
    patient.email, patient.phone = "kept@example.com", "+13125550199"
    db_session.commit()
    seed.seed_patients(db_session)
    assert (patient.email, patient.phone) == ("kept@example.com", "+13125550199")
    reason = select(Intake.reason_for_visit).where(Intake.patient_id == patient.id)
    assert db_session.scalars(reason).all() == [seed.INTAKES[0][1]]


@pytest.mark.db
def test_e03_req_07_seeding_twice_gives_each_doctor_the_opening_hours_once(
    db_session: Session,
) -> None:
    for _ in range(2):
        seed.seed_staff(db_session, STAFF_PASSWORD)
    doctors = db_session.scalars(select(StaffUser.id).where(StaffUser.role == "DOCTOR")).all()
    stored = db_session.scalars(select(WeeklyHours)).all()
    expected = [(d, *hours) for d in doctors for hours in seed.OPENING_HOURS]
    assert len(expected) == 18
    found = [(h.doctor_id, h.weekday, h.start_time, h.end_time) for h in stored]
    assert sorted(found) == sorted(expected)

    # Hours that a doctor has changed stay changed, also when they removed them all.
    db_session.execute(delete(WeeklyHours).where(WeeklyHours.doctor_id == doctors[0]))
    db_session.commit()
    seed.seed_staff(db_session, STAFF_PASSWORD)
    left = set(db_session.scalars(select(WeeklyHours.doctor_id)))
    assert left == set(doctors[1:])
