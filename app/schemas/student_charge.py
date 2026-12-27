from pydantic import BaseModel, ConfigDict
from typing import Optional
from decimal import Decimal
from datetime import date


class StudentChargeCreate(BaseModel):
    student_id: int
    fee_head_id: int
    academic_period_id: int
    description: Optional[str] = None
    amount: Decimal
    due_date: date
    is_optional: bool = False


class StudentChargeResponse(BaseModel):
    id: int
    student_id: int
    fee_head_id: int
    academic_period_id: Optional[int]
    description: Optional[str]
    amount: Decimal
    due_date: date
    is_optional: bool

    model_config = ConfigDict(from_attributes=True)