from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.post("", response_model=schemas.TransactionRead, status_code=201)
def create_transaction(payload: schemas.TransactionCreate, db: Session = Depends(get_db)):
    tx = models.Transaction(**payload.model_dump())
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return tx


@router.get("", response_model=list[schemas.TransactionRead])
def list_transactions(db: Session = Depends(get_db)):
    return db.scalars(select(models.Transaction).order_by(models.Transaction.date.desc())).all()


@router.get("/summary", response_model=list[schemas.CategorySummary])
def transaction_summary(db: Session = Depends(get_db)):
    stmt = (
        select(
            models.Transaction.category, 
            func.sum(models.Transaction.amount_cents).label("total_cents")
        )
        .group_by(models.Transaction.category)
        .order_by(models.Transaction.category)
    )
    return db.execute(stmt).all()

@router.get("/summary/spending", response_model=list[schemas.CategorySummary])
def spending_summary(db: Session = Depends(get_db)):
    stmt = (
        select(
            models.Transaction.category, 
            func.sum(models.Transaction.amount_cents).label("total_cents")
        )
        .where(models.Transaction.amount_cents < 0)
        .group_by(models.Transaction.category)
        .order_by(models.Transaction.category)
    )
    return db.execute(stmt).all()


@router.get("/{tx_id}", response_model=schemas.TransactionRead)
def get_transaction(tx_id: int, db: Session = Depends(get_db)):
    tx = db.get(models.Transaction, tx_id)
    if tx is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return tx


@router.put("/{tx_id}", response_model=schemas.TransactionRead)
def update_transaction(tx_id: int, payload: schemas.TransactionCreate, db: Session = Depends(get_db)):
    tx = db.get(models.Transaction, tx_id)
    if tx is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    for field, value in payload.model_dump().items():
        setattr(tx, field, value)
    db.commit()
    db.refresh(tx)
    return tx


@router.delete("/{tx_id}", status_code=204)
def delete_transaction(tx_id: int, db: Session = Depends(get_db)):
    tx = db.get(models.Transaction, tx_id)
    if tx is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    db.delete(tx)
    db.commit()
