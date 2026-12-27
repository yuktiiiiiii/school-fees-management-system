from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.fee_head import FeeHead
from app.schemas.fee_head import (
    FeeHeadCreate,
    FeeHeadUpdate,
    FeeHeadResponse
)

router = APIRouter(
    prefix="/fee-heads",
    tags=["Fee Structure Management"]
)


# 1. Create Fee Head
@router.post("/", response_model=FeeHeadResponse)
def create_fee_head(
    fee_head: FeeHeadCreate,
    db: Session = Depends(get_db)
):
    new_fee_head = FeeHead(**fee_head.model_dump())

    db.add(new_fee_head)

    try:
        db.commit()
        db.refresh(new_fee_head)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Fee head already exists"
        )

    return new_fee_head


# 2. View All Fee Heads
@router.get("/", response_model=list[FeeHeadResponse])
def get_fee_heads(db: Session = Depends(get_db)):
    return db.query(FeeHead).filter(
        FeeHead.is_active == True
    ).all()


# 3. Update Fee Head
@router.put("/{fee_head_id}", response_model=FeeHeadResponse)
def update_fee_head(
    fee_head_id: int,
    updated_data: FeeHeadUpdate,
    db: Session = Depends(get_db)
):
    fee_head = db.query(FeeHead).filter(
        FeeHead.id == fee_head_id,
        FeeHead.is_active == True
    ).first()

    if not fee_head:
        raise HTTPException(status_code=404, detail="Fee head not found")

    for key, value in updated_data.model_dump(exclude_unset=True).items():
        setattr(fee_head, key, value)

    try:
        db.commit()
        db.refresh(fee_head)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Fee head name already exists")

    return fee_head


# 4. Deactivate Fee Head
@router.delete("/{fee_head_id}")
def deactivate_fee_head(
    fee_head_id: int,
    db: Session = Depends(get_db)
):
    fee_head = db.query(FeeHead).filter(
        FeeHead.id == fee_head_id,
        FeeHead.is_active == True
    ).first()

    if not fee_head:
        raise HTTPException(status_code=404, detail="Fee head not found")

    fee_head.is_active = False
    db.commit()

    return {"message": "Fee head deactivated successfully"}
