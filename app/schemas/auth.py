from pydantic import BaseModel
from typing import Literal


class UserCreate(BaseModel):
    username: str
    email: str
    password: str
    role: Literal["admin", "accountant"]


class LoginRequest(BaseModel):
    username: str
    password: str
    selected_role: Literal[
        "admin",
        "accountant",
        "student",
        "parent",
        "alumni",
        "teacher"
    ]


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    role: str
    is_active: bool