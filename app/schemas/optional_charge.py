from pydantic import BaseModel, Field
from decimal import Decimal
from datetime import date


class OptionalChargeCreate(BaseModel):
    student_ids: list[int] = Field(min_length=1)
    fee_head_id: int
    academic_period_id: int
    description: str | None = None
    amount: Decimal = Field(gt=0)
    due_date: date


class OptionalChargeResponse(BaseModel):
    id: int
    student_id: int
    fee_head_id: int
    academic_period_id: int | None
    description: str | None
    amount: Decimal
    due_date: date
    is_optional: bool

    model_config = {"from_attributes": True}