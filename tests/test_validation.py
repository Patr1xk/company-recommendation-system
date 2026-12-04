import pytest
from pydantic import ValidationError

from consumer.validation import CompanyEvent


def make_event(**changes):
    event = {
        "type": "company-upserted",
        "registrationNumber": "SYN-000001",
        "updatedAt": "2026-08-14T09:00:00+08:00",
        "data": {"companyName": "Example Company"},
    }
    event.update(changes)
    return event


def test_registration_is_normalized():
    event = CompanyEvent.model_validate(
        make_event(registrationNumber=" syn-000001 ")
    )

    assert event.registrationNumber == "SYN-000001"


def test_missing_timezone_assumes_utc_plus_eight():
    event = CompanyEvent.model_validate(
        make_event(updatedAt="2026-08-14T09:00:00")
    )

    assert event.updatedAt.utcoffset().total_seconds() == 8 * 3600


def test_upsert_requires_data():
    payload = make_event()
    del payload["data"]

    with pytest.raises(ValidationError):
        CompanyEvent.model_validate(payload)


def test_struck_off_accepts_missing_data():
    payload = make_event(type="company-struck-off")
    del payload["data"]

    event = CompanyEvent.model_validate(payload)

    assert event.type == "company-struck-off"
    assert event.data is None


def test_blank_registration_is_rejected():
    with pytest.raises(ValidationError):
        CompanyEvent.model_validate(
            make_event(registrationNumber="   ")
        )