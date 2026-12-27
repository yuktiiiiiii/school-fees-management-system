from sqlalchemy import Column, Integer, ForeignKey, Numeric

from app.database import Base


class InvoiceItem(Base):
    __tablename__ = "invoice_items"

    id = Column(Integer, primary_key=True, index=True)

    invoice_id = Column(
        Integer,
        ForeignKey("invoices.id"),
        nullable=False
    )

    charge_id = Column(
        Integer,
        ForeignKey("student_charges.id"),
        nullable=False
    )

    amount = Column(Numeric(10, 2), nullable=False)