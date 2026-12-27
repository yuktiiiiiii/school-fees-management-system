from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.sql import func

from app.database import Base


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)

    admission_no = Column(String(50), unique=True, nullable=False, index=True)

    full_name = Column(String(150), nullable=False)

    class_name = Column(String(30), nullable=False)

    section = Column(String(10), nullable=False)

    guardian_name = Column(String(150))

    phone = Column(String(15))

    address = Column(String(300))

    status = Column(String(20), nullable=False, default="Active")

    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())