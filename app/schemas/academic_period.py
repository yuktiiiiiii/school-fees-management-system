from pydantic import BaseModel, ConfigDict, field_validator
from datetime import date
from typing import Literal


class AcademicPeriodCreate(BaseModel):
    academic_year: str
    quarter: Literal["Q1", "Q2", "Q3", "Q4"]
    start_date: date
    end_date: date

    @field_validator("end_date")
    @classmethod
    def validate_dates(cls, value, info):
        start_date = info.data.get("start_date")

        if start_date and value <= start_date:
            raise ValueError("End date must be after start date")

        return value


class AcademicPeriodResponse(BaseModel):
    id: int
    academic_year: str
    quarter: str
    start_date: date
    end_date: date

    model_config = ConfigDict(from_attributes=True)