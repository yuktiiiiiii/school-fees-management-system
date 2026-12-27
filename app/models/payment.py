from sqlalchemy import (
    Column, Integer, String, Date, ForeignKey, Numeric, DateTime
)
from sqlalchemy.sql import func

from app.database import Base


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)

    receipt_number = Column(String(50), unique=True, nullable=False)

    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        nullable=False
    )

    amount = Column(Numeric(10, 2), nullable=False)

    payment_date = Column(Date, nullable=False)

    payment_method = Column(String(30), nullable=False)

    reference_number = Column(String(100))

    status = Column(String(20), default="successful")

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )