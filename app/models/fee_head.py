from sqlalchemy import Column, Integer, String, Boolean, Numeric

from app.database import Base


class FeeHead(Base):
    __tablename__ = "fee_heads"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), unique=True, nullable=False)

    description = Column(String(250))

    default_amount = Column(Numeric(10, 2), nullable=False)

    is_recurring = Column(Boolean, default=True)

    is_active = Column(Boolean, default=True)