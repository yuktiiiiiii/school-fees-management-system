from sqlalchemy import Column, Integer, String, Date, UniqueConstraint

from app.database import Base


class AcademicPeriod(Base):
    __tablename__ = "academic_periods"

    id = Column(Integer, primary_key=True, index=True)

    academic_year = Column(String(20), nullable=False)

    quarter = Column(String(10), nullable=False)

    start_date = Column(Date, nullable=False)

    end_date = Column(Date, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "academic_year",
            "quarter",
            name="unique_academic_quarter"
        ),
    )