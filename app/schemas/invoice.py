from pydantic import BaseModel, ConfigDict
from decimal import Decimal
from datetime import date
from typing import Optional


class InvoiceCreate(BaseModel):
    student_id: int
    academic_period_id: int
    invoice_date: date
    due_date: date


class QuarterlyInvoiceGenerate(BaseModel):
    academic_period_id: int
    invoice_date: date
    due_date: date
    student_id: Optional[int] = None


class InvoiceResponse(BaseModel):
    id: int
    invoice_number: str
    student_id: int
    academic_period_id: int
    invoice_date: date
    due_date: date
    total_amount: Decimal
    status: str

    model_config = ConfigDict(from_attributes=True)