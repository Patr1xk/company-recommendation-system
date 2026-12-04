from typing import Literal
from pydantic import (
    AwareDatetime, BaseModel, Field,
    field_validator, model_validator,
)
from datetime import datetime, timedelta, timezone

class CompanyData(BaseModel):
    companyName: str | None = None
    natureOfBusiness: str | None = None
    state: str | None = None
    industry: str | None = None


class CompanyEvent(BaseModel):
    type: Literal["company-upserted", "company-struck-off"] 
    registrationNumber: str = Field(
        min_length=1,
        pattern=r"\S",
    )
    updatedAt: AwareDatetime
    data: CompanyData | None = None

    # Validate that the registrationNumber field is normalized to uppercase and stripped of whitespace
    @field_validator("registrationNumber")
    @classmethod
    def normalize_registration(cls, value: str) -> str:
        return value.strip().upper()

    # Validate that the updatedAt field is timezone-aware, and if not, add a default timezone of UTC+8
    @field_validator("updatedAt", mode="before")
    @classmethod
    def add_missing_timezone(cls, value):
        if isinstance(value, str):
            value = datetime.fromisoformat(value)

        if isinstance(value, datetime) and value.tzinfo is None:
            value = value.replace(
                tzinfo=timezone(timedelta(hours=8))
            )

        return value

    # Validate that the data field is required for company-upserted events
    @model_validator(mode="after")
    def require_upsert_data(self):
        if self.type == "company-upserted" and self.data is None:
            raise ValueError("company-upserted requires data")

        return self