from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="Collector")


class TransactionIn(BaseModel):
    product: str = Field(min_length=1)
    quantity: int = Field(gt=0, le=100)
    unit_price: float = Field(gt=0)
    sold_at: Optional[datetime] = None


class Transaction(BaseModel):
    id: int
    product: str
    quantity: int
    unit_price: float
    sold_at: datetime


transactions: List[Transaction] = []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/transactions", response_model=Transaction, status_code=201)
def create_transaction(t: TransactionIn):
    tx = Transaction(
        id=len(transactions) + 1,
        product=t.product,
        quantity=t.quantity,
        unit_price=t.unit_price,
        sold_at=t.sold_at or datetime.now(),
    )
    transactions.append(tx)
    return tx


@app.get("/transactions", response_model=List[Transaction])
def list_transactions():
    return transactions
