from sqlalchemy import (
    Column, Integer, String, Date, ForeignKey, Numeric, DateTime
)
from sqlalchemy.sql import func

from app.database import Base


class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, index=True)

    invoice_number = Column(String(50), unique=True, nullable=False)

    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        nullable=False
    )

    academic_period_id = Column(
        Integer,
        ForeignKey("academic_periods.id"),
        nullable=False
    )

    invoice_date = Column(Date, nullable=False)

    due_date = Column(Date)

    total_amount = Column(Numeric(10, 2), nullable=False)

    status = Column(String(20), default="unpaid")

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )