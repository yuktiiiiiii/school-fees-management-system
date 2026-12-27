from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict


class OutstandingItem(BaseModel):
    charge_id: int
    fee_head_name: str
    description: Optional[str] = None
    academic_year: Optional[str] = None
    quarter: Optional[str] = None
    due_date: Optional[date] = None
    charge_amount: Decimal
    paid_amount: Decimal
    outstanding_balance: Decimal

    model_config = ConfigDict(from_attributes=True)


class OutstandingResponse(BaseModel):
    student_id: int
    student_name: str
    admission_no: str
    total_charges: Decimal
    total_paid: Decimal
    outstanding_balance: Decimal
    items: list[OutstandingItem]