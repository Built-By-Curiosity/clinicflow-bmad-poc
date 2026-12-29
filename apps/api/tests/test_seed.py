import re
from collections import Counter

import pytest
from conftest import STAFF_PASSWORD
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from clinicflow_api import seed
from clinicflow_api.auth.models import StaffUser
from clinicflow_api.core.config import load_settings
from clinicflow_api.patients.models import Patient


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
