from pydantic import BaseModel, ConfigDict, Field
from decimal import Decimal
from datetime import date
from typing import Optional


class PaymentAllocationCreate(BaseModel):
    charge_id: int
    allocated_amount: Decimal = Field(gt=0)


class PaymentCreate(BaseModel):
    student_id: int
    amount: Decimal = Field(gt=0)
    payment_date: date
    payment_method: str
    reference_number: Optional[str] = None
    allocations: list[PaymentAllocationCreate] = Field(min_length=1)


class PaymentResponse(BaseModel):
    id: int
    receipt_number: str
    student_id: int
    amount: Decimal
    payment_date: date
    payment_method: str
    reference_number: Optional[str]
    status: str

    model_config = ConfigDict(from_attributes=True)