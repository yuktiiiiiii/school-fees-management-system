from datetime import date
from typing import Optional, Literal

from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class HostelCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    hostel_type: Literal["Boys", "Girls", "Co-ed"]
    address: Optional[str] = None
    quarterly_fee: Decimal = Field(ge=0)


class HostelResponse(BaseModel):
    id: int
    name: str
    hostel_type: str
    address: Optional[str]
    quarterly_fee: Decimal
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class HostelRoomCreate(BaseModel):
    hostel_id: int
    room_number: str = Field(min_length=1, max_length=30)
    floor: Optional[str] = None
    capacity: int = Field(gt=0)


class HostelRoomResponse(BaseModel):
    id: int
    hostel_id: int
    room_number: str
    floor: Optional[str]
    capacity: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class HostelAllocationCreate(BaseModel):
    student_id: int
    room_id: int
    allocated_on: date


class HostelAllocationResponse(BaseModel):
    id: int
    student_id: int
    room_id: int
    allocated_on: date
    vacated_on: Optional[date]
    is_active: bool

    model_config = ConfigDict(from_attributes=True)

class HostelFeeGenerate(BaseModel):
    academic_period_id: int
    fee_head_id: int
    due_date: date