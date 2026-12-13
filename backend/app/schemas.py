from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    field_validator,
)


class Patient(BaseModel):
    weeks: int = Field(ge=0, le=42, strict=True)

    @field_validator("weeks", mode="before")
    @classmethod
    def parse_weeks(cls, value):
        if isinstance(value, str) and value.isdecimal() and len(value) <= 2:
            return int(value)
        return value


class Answers(BaseModel):
    regular_iron_tablets: StrictBool = Field(alias="iron")
    long_term_paleness: StrictBool = Field(alias="pallor")
    family_transfusion_history: StrictBool = Field(alias="family")


class Context(BaseModel):
    patient: Patient
    answers: Answers
    debug_overlay: StrictBool = False


class Screening(BaseModel):
    severity: Literal["red", "yellow", "green"]
    value: str
    summary: str
    action: str
    labs: list[str]
    metrics: dict[str, StrictBool | StrictInt | StrictFloat | StrictStr]
    debug_overlay: str | None = None
