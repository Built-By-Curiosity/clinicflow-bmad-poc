"""CLIN-6: find a patient, or register them with intake."""

from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any

import pytest
from conftest import NEW_PATIENT, OPTIONAL_ANSWERS, Desk, rows
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from clinicflow_api.auth.models import Role
from clinicflow_api.db import get_engine
from clinicflow_api.patients.models import Intake, Patient
from clinicflow_api.seed import PATIENTS

pytestmark = pytest.mark.db

FIRST, LAST, BORN, PHONE = PATIENTS[0]
AS_SEEDED = NEW_PATIENT | {"first_name": FIRST, "last_name": LAST, "date_of_birth": str(BORN)}


def search(desk: Desk, **body: Any) -> Any:
    return desk.api.post("/patients/search", headers=desk.header, json=body)


def register(desk: Desk, body: dict[str, Any]) -> Any:
    return desk.api.post("/patients", headers=desk.header, json=body)


def found(res: Any) -> list[int]:
    assert res.status_code == 200
    return [p["id"] for p in res.json()]


def assert_refused(desk: Desk, db: Session, body: dict[str, Any], status: int = 422) -> Any:
    before = rows(db, Patient), rows(db, Intake)
    res = register(desk, body)
    assert res.status_code == status
    assert (rows(db, Patient), rows(db, Intake)) == before
    return res.json()


@pytest.mark.parametrize("last_name", [LAST, LAST.lower(), f"  {LAST.upper()} "])
def test_req_01_last_name_and_birth_date_find_the_patient(desk: Desk, last_name: str) -> None:
    res = search(desk, last_name=last_name, date_of_birth=str(BORN))
    assert res.json() == [
        {
            "id": desk.patient_a,
            "first_name": FIRST,
            "last_name": LAST,
            "date_of_birth": str(BORN),
            "phone": PHONE,
        }
    ]


def test_req_01_an_accent_matches_in_either_encoding(desk: Desk) -> None:
    id_ = register(desk, NEW_PATIENT | {"last_name": "Dr\u00e1keford"}).json()["id"]
    born = NEW_PATIENT["date_of_birth"]
    assert found(search(desk, last_name="Dra\u0301keford", date_of_birth=born)) == [id_]


def test_req_01_both_must_match(desk: Desk) -> None:
    assert found(search(desk, last_name=LAST, date_of_birth="1984-03-13")) == []
    assert found(search(desk, last_name=LAST[:-1], date_of_birth=str(BORN))) == []
    assert found(search(desk, last_name="%", date_of_birth=str(BORN))) == []


@pytest.mark.parametrize(
    "phone",
    ["+13125550101", "(312) 555-0101", "312.555.0101", "1 312 555 0101", " +1 312-555-0101 "],
)
def test_req_02_phone_finds_the_patient_in_any_usual_notation(desk: Desk, phone: str) -> None:
    assert found(search(desk, phone=phone)) == [desk.patient_a]


def test_req_02_a_shared_phone_finds_the_whole_family(desk: Desk) -> None:
    child = register(desk, NEW_PATIENT | {"phone": PHONE}).json()["id"]
    assert found(search(desk, phone=PHONE)) == [child, desk.patient_a]
    assert found(search(desk, phone="312 555 0199")) == []


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"last_name": LAST},
        {"last_name": "  ", "date_of_birth": str(BORN)},
        {"date_of_birth": str(BORN)},
        {"last_name": LAST, "phone": PHONE},
        {"last_name": LAST, "date_of_birth": str(BORN), "phone": PHONE},
        {"phone": "555-0101"},
        {"phone": ""},
    ],
)
def test_req_01_and_02_incomplete_or_mixed_search_is_422(desk: Desk, body: dict[str, str]) -> None:
    assert search(desk, **body).status_code == 422


def test_req_03_required_fields_alone_are_enough(desk: Desk, db_session: Session) -> None:
    res = register(desk, NEW_PATIENT | {"phone": "(312) 555-0141", "email": " ", "address": ""})
    assert res.status_code == 201
    patient = db_session.get_one(Patient, res.json()["id"])
    assert (patient.phone, patient.email) == (NEW_PATIENT["phone"], None)
    intake = db_session.scalars(select(Intake).where(Intake.patient_id == patient.id)).one()
    for field in ("reason_for_visit", "allergies", "emergency_contact_name"):
        assert getattr(intake, field) == NEW_PATIENT[field]
    assert intake.emergency_contact_phone == NEW_PATIENT["emergency_contact_phone"]
    assert (intake.address, intake.current_medications, intake.known_conditions) == (None,) * 3


def test_req_03_optional_answers_are_stored(desk: Desk, db_session: Session) -> None:
    id_ = register(desk, NEW_PATIENT | OPTIONAL_ANSWERS).json()["id"]
    assert db_session.get_one(Patient, id_).email == OPTIONAL_ANSWERS["email"]
    intake = db_session.scalars(select(Intake).where(Intake.patient_id == id_)).one()
    for field in ("address", "current_medications", "known_conditions"):
        assert getattr(intake, field) == OPTIONAL_ANSWERS[field]


def test_req_08_a_registered_patient_can_be_found_and_booked(desk: Desk) -> None:
    id_ = register(desk, NEW_PATIENT | {"last_name": "Drakeford  Lee"}).json()["id"]
    born = NEW_PATIENT["date_of_birth"]
    assert found(search(desk, last_name="drakeford lee", date_of_birth=born)) == [id_]
    assert desk.book(patient_id=id_, length_minutes=30).status_code == 201


@pytest.mark.parametrize("field", NEW_PATIENT)
def test_req_04_and_inv_8_each_required_field(desk: Desk, db_session: Session, field: str) -> None:
    assert_refused(desk, db_session, {k: v for k, v in NEW_PATIENT.items() if k != field})
    assert_refused(desk, db_session, NEW_PATIENT | {field: "  "})


@pytest.mark.parametrize(
    "change",
    [
        {"date_of_birth": "0085-04-23"},
        {"date_of_birth": "1899-12-31"},
        {"phone": "12345"},
        {"phone": "312 555 0141 call after 5"},
        {"phone": "(012) 555-0141"},
        {"phone": "+0044 20 7946 0958"},
        {"emergency_contact_phone": "none"},
        {"email": "wilhelmina.example.com"},
        {"phone": "+44 (0)20 7946 0958"},
        {"first_name": "Wil\x00helmina"},
        {"last_name": "\x1c"},  # white space to Python, but not to Pydantic
        {"last_name": "\u0958" * 60},  # 120 characters once normalised
        {"allergies": "x" * 1001},
    ],
)
def test_inv_8_bad_value(desk: Desk, db_session: Session, change: dict[str, str]) -> None:
    assert_refused(desk, db_session, NEW_PATIENT | change)


def test_inv_8_birth_date_after_the_clinics_today(desk: Desk, db_session: Session) -> None:
    body = NEW_PATIENT | {"date_of_birth": "2026-01-06"}
    answer = assert_refused(desk, db_session, body)
    assert answer == {"detail": "date of birth is in the future"}
    assert register(desk, NEW_PATIENT | {"date_of_birth": "2026-01-05"}).status_code == 201


def test_the_earliest_birth_date_is_accepted(desk: Desk) -> None:
    assert register(desk, NEW_PATIENT | {"date_of_birth": "1900-01-01"}).status_code == 201


def test_phone_from_another_country(desk: Desk, db_session: Session) -> None:
    id_ = register(desk, NEW_PATIENT | {"phone": "+44 20 7946 0958"}).json()["id"]
    assert db_session.get_one(Patient, id_).phone == "+442079460958"


def test_req_05_none_known_is_a_complete_answer(desk: Desk) -> None:
    assert register(desk, NEW_PATIENT | {"allergies": "none known"}).status_code == 201


def test_req_06_a_likely_duplicate_is_named_and_not_created(
    desk: Desk, db_session: Session
) -> None:
    body = AS_SEEDED | {"first_name": f" {FIRST.upper()}", "last_name": LAST.lower()}
    answer = assert_refused(desk, db_session, body, 409)
    assert answer["detail"] == "possible duplicate"
    assert [(p["id"], p["phone"]) for p in answer["matches"]] == [(desk.patient_a, PHONE)]


@pytest.mark.parametrize("field", ["first_name", "last_name", "date_of_birth"])
def test_req_06_one_difference_is_no_duplicate(desk: Desk, field: str) -> None:
    assert register(desk, AS_SEEDED | {field: NEW_PATIENT[field]}).status_code == 201


def test_req_07_confirmed_duplicate_is_created(desk: Desk) -> None:
    res = register(desk, AS_SEEDED | {"confirm_duplicate": True})
    assert res.status_code == 201
    same_name = found(search(desk, last_name=LAST, date_of_birth=str(BORN)))
    assert same_name == [desk.patient_a, res.json()["id"]]


def test_inv_5_doctor_is_403_and_nobody_lists_all_patients(
    api: TestClient, auth_header: Callable[[Role], dict[str, str]], db_session: Session
) -> None:
    doctor = auth_header(Role.DOCTOR)
    assert api.post("/patients", headers=doctor, json=NEW_PATIENT).status_code == 403
    res = api.post("/patients/search", headers=doctor, json={"phone": PHONE})
    assert res.status_code == 403
    assert rows(db_session, Patient) == 0
    admin = auth_header(Role.ADMIN)
    assert api.post("/patients", headers=admin, json=NEW_PATIENT).status_code == 201
    assert api.get("/patients", headers=admin).status_code == 405


@pytest.fixture
def remove_registered(committed_desk: Desk) -> Iterator[None]:
    yield
    with Session(get_engine()) as db:
        ids = select(Patient.id).where(Patient.last_name == NEW_PATIENT["last_name"])
        db.execute(delete(Intake).where(Intake.patient_id.in_(ids)))
        db.execute(delete(Patient).where(Patient.last_name == NEW_PATIENT["last_name"]))
        db.commit()


@pytest.mark.usefixtures("remove_registered")
def test_req_06_two_equal_registrations_at_once_create_one(committed_desk: Desk) -> None:
    with ThreadPoolExecutor(2) as pool:
        for round_ in range(20):
            barrier = Barrier(2)
            body = NEW_PATIENT | {"first_name": f"Wilhelmina {round_}"}

            def request(_: int, body: dict[str, Any] = body, barrier: Barrier = barrier) -> int:
                barrier.wait()
                status: int = register(committed_desk, body).status_code
                return status

            assert sorted(pool.map(request, range(2))) == [201, 409]
