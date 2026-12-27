from pydantic import BaseModel, ConfigDict
from typing import Optional, Literal


StudentStatus = Literal[
    "Active",
    "Graduated",
    "Transferred",
    "Withdrawn",
    "Archived"
]


class StudentCreate(BaseModel):
    admission_no: str
    full_name: str
    class_name: str
    section: str
    guardian_name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None


class StudentUpdate(BaseModel):
    full_name: Optional[str] = None
    class_name: Optional[str] = None
    section: Optional[str] = None
    guardian_name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None


class StudentStatusUpdate(BaseModel):
    status: StudentStatus


class StudentResponse(BaseModel):
    id: int
    admission_no: str
    full_name: str
    class_name: str
    section: str
    guardian_name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    status: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)