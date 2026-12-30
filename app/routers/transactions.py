from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db

router = APIRouter(prefix="/transactions", tags=["transactions"])


def _apply_date_range(stmt: Select, start: date | None, end: date | None) -> Select:
    """Validate and apply inclusive date-range filters to a Transaction query."""

    if start is not None and end is not None and start > end:
        raise HTTPException(
            status_code = 400,
            detail = "Invalid date range: 'start' must not be greater than 'end'",
        )
    
    if start is not None:
        stmt = stmt.where(models.Transaction.date >= start)
    if end is not None:
        stmt = stmt.where(models.Transaction.date <= end)
    return stmt


@router.post("", response_model=schemas.TransactionRead, status_code=201)
def create_transaction(payload: schemas.TransactionCreate, db: Session = Depends(get_db)):
    tx = models.Transaction(**payload.model_dump())
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return tx


@router.get("", response_model=list[schemas.TransactionRead])
def list_transactions(
    start: date | None = None, 
    end: date | None = None, 
    db: Session = Depends(get_db)
):
    
    stmt = _apply_date_range(
        select(models.Transaction).order_by(models.Transaction.date.desc()),
        start,
        end,
    )
    return db.scalars(stmt).all()


@router.get("/summary", response_model=list[schemas.CategorySummary])
def transaction_summary(
    start: date | None = None,
    end: date | None = None,
    db: Session = Depends(get_db),
):
    
    stmt = (
        select(
            models.Transaction.category,
            func.sum(models.Transaction.amount_cents).label("total_cents"),
        )
        .group_by(models.Transaction.category)
        .order_by(models.Transaction.category)
    )
    stmt = _apply_date_range(stmt, start, end)
    return db.execute(stmt).all()


@router.get("/summary/spending", response_model=list[schemas.CategorySummary])
def spending_summary(
    start: date | None = None,
    end: date | None = None,
    db: Session = Depends(get_db),
): # same as transaction_summary() but with amount_cents < 0.
    
    stmt = (
        select(
            models.Transaction.category,
            func.sum(models.Transaction.amount_cents).label("total_cents"),
        )
        .where(models.Transaction.amount_cents < 0)
        .group_by(models.Transaction.category)
        .order_by(models.Transaction.category)
    )
    stmt = _apply_date_range(stmt, start, end)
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
