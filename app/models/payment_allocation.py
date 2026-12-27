from sqlalchemy import Column, Integer, ForeignKey, Numeric
from app.database import Base


class PaymentAllocation(Base):
    __tablename__ = "payment_allocations"

    id = Column(Integer, primary_key=True, index=True)

    payment_id = Column(
        Integer,
        ForeignKey("payments.id"),
        nullable=False
    )

    charge_id = Column(
        Integer,
        ForeignKey("student_charges.id"),
        nullable=False
    )

    invoice_item_id = Column(
        Integer,
        ForeignKey("invoice_items.id"),
        nullable=True
    )

    allocated_amount = Column(
        Numeric(10, 2),
        nullable=False
    )