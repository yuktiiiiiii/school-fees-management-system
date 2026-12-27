from pydantic import BaseModel, EmailStr, Field
from typing import Optional


class TeacherAccountCreate(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)
    employee_id: str = Field(min_length=1, max_length=50)
    full_name: str = Field(min_length=1, max_length=150)
    phone: Optional[str] = None
    subject: Optional[str] = None
    designation: Optional[str] = None
