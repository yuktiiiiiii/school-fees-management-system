from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    Date,
    ForeignKey,
    Numeric,
    DateTime
)
from sqlalchemy.sql import func

from app.database import Base


class StudentCharge(Base):
    __tablename__ = "student_charges"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        nullable=False
    )

    fee_head_id = Column(
        Integer,
        ForeignKey("fee_heads.id"),
        nullable=False
    )

    academic_period_id = Column(
        Integer,
        ForeignKey("academic_periods.id"),
        nullable=True
    )

    description = Column(String(200))

    amount = Column(Numeric(10, 2), nullable=False)

    due_date = Column(Date)

    is_optional = Column(Boolean, default=False)

    source = Column(String(30), default="regular", nullable=False)

    source_reference_id = Column(Integer, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )