from pydantic import BaseModel, ConfigDict
from typing import Optional
from decimal import Decimal


class FeeHeadCreate(BaseModel):
    name: str
    description: Optional[str] = None
    default_amount: Decimal
    is_recurring: bool = True


class FeeHeadUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    default_amount: Optional[Decimal] = None
    is_recurring: Optional[bool] = None


class FeeHeadResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    default_amount: Decimal
    is_recurring: bool
    is_active: bool

    model_config = ConfigDict(from_attributes=True)