import re
import unicodedata
from datetime import date
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    model_validator,
)

from clinicflow_api.core.fields import Email, RequiredText


def _one_spelling(name: object) -> object:
    """Single spaces, and one encoding for accented letters, so that equal names compare equal."""
    return " ".join(unicodedata.normalize("NFC", name).split()) if isinstance(name, str) else name


def _to_e164(value: str) -> str:
    """A phone number as + and digits only. Without a country code it is a US number."""
    if not re.fullmatch(r"\+?[0-9 ().-]+", value):
        raise ValueError("Phone number has characters that do not belong in one")
    digits = re.sub(r"[^0-9]", "", value)
    if value.startswith("+") and not digits.startswith("1"):
        if "(0)" in value:
            raise ValueError("Leave out the (0) after the country code")
        if not re.fullmatch(r"[2-9][0-9]{7,14}", digits):
            raise ValueError("Phone number is not possible")
        return f"+{digits}"
    us_number = re.fullmatch(r"1?([2-9][0-9]{2}[2-9][0-9]{6})", digits)
    if not us_number:
        raise ValueError("Phone number needs 10 digits, or + and a country code")
    return f"+1{us_number[1]}"


def _blank_is_none(value: object) -> object:
    return None if isinstance(value, str) and not value.strip() else value


# Respelled before the length checks, because that can empty a name or make it longer.
PersonName = Annotated[RequiredText, Field(max_length=100), BeforeValidator(_one_spelling)]
Phone = Annotated[RequiredText, Field(max_length=40), AfterValidator(_to_e164)]
LongText = Annotated[RequiredText, Field(max_length=1000)]
_optional = BeforeValidator(_blank_is_none)


class PatientSearch(BaseModel):
    """Last name and date of birth together, or a phone number."""

    last_name: PersonName | None = None
    date_of_birth: date | None = None
    phone: Phone | None = None

    @model_validator(mode="after")
    def _one_complete_way_to_search(self) -> Self:
        by_name = (self.last_name is not None, self.date_of_birth is not None)
        by_phone = self.phone is not None
        if by_name != ((False, False) if by_phone else (True, True)):
            raise ValueError("Give last name and date of birth, or only a phone number")
        return self


class RegisterPatientRequest(BaseModel):
    first_name: PersonName
    last_name: PersonName
    # An earlier year is a typing mistake, such as 0085 (owner, 2026-12-30).
    date_of_birth: Annotated[date, Field(ge=date(1900, 1, 1))]
    phone: Phone
    reason_for_visit: Annotated[RequiredText, Field(max_length=500)]
    allergies: LongText
    emergency_contact_name: Annotated[RequiredText, Field(max_length=200)]
    emergency_contact_phone: Phone
    email: Annotated[Email | None, _optional] = None
    address: Annotated[Annotated[RequiredText, Field(max_length=500)] | None, _optional] = None
    current_medications: Annotated[LongText | None, _optional] = None
    known_conditions: Annotated[LongText | None, _optional] = None
    confirm_duplicate: bool = False


class PatientListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    first_name: str
    last_name: str
    date_of_birth: date
    phone: str


class DuplicateWarning(BaseModel):
    """Nothing was created: these patients have the same name and date of birth."""

    detail: Literal["possible duplicate"] = "possible duplicate"
    matches: list[PatientListItem]
