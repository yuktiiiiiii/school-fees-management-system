from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    ForeignKey,
    Date,
    Numeric,
    UniqueConstraint
)
from sqlalchemy.orm import relationship
from app.database import Base


class Hostel(Base):
    __tablename__ = "hostels"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), nullable=False, unique=True)
    hostel_type = Column(String(20), nullable=False)
    address = Column(String(255), nullable=True)

    quarterly_fee = Column(Numeric(10, 2), nullable=False, default=0)

    is_active = Column(Boolean, default=True)

    rooms = relationship("HostelRoom", back_populates="hostel")


class HostelRoom(Base):
    __tablename__ = "hostel_rooms"

    id = Column(Integer, primary_key=True, index=True)

    hostel_id = Column(
        Integer,
        ForeignKey("hostels.id"),
        nullable=False
    )

    room_number = Column(String(30), nullable=False)
    floor = Column(String(30), nullable=True)
    capacity = Column(Integer, nullable=False)

    is_active = Column(Boolean, default=True)

    hostel = relationship("Hostel", back_populates="rooms")
    allocations = relationship("StudentHostelAllocation", back_populates="room")
    vacated_on = Column(Date, nullable=True)
    __table_args__ = (
        UniqueConstraint(
            "hostel_id",
            "room_number",
            name="unique_room_per_hostel"
        ),
    )


class StudentHostelAllocation(Base):
    __tablename__ = "student_hostel_allocations"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        nullable=False
    )

    room_id = Column(
        Integer,
        ForeignKey("hostel_rooms.id"),
        nullable=False
    )

    allocated_on = Column(Date, nullable=False)
    vacated_on = Column(Date, nullable=True)

    is_active = Column(Boolean, default=True)

    student = relationship("Student")
    room = relationship("HostelRoom", back_populates="allocations")