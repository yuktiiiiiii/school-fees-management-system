from pydantic import BaseModel, EmailStr, Field
from typing import Literal


class StudentPortalAccountCreate(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)
    student_id: int = Field(gt=0)
    role: Literal["student", "alumni"]