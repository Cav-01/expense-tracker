from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class TransactionCreate(BaseModel):
    amount_cents: int = Field(description="Amount in cents. Negative = expense.")
    date: date
    category: str = Field(min_length=1, max_length=50)
    description: str = Field(default="", max_length=200)


class TransactionRead(TransactionCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int


class CategorySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category: str
    total_cents: int