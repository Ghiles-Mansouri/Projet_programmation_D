import json
import os
from datetime import datetime
from typing import List, Optional

import redis
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="Collector")

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
QUEUE = "events:transactions"
redis_client = redis.Redis(
    host=REDIS_HOST, port=6379, decode_responses=True, socket_connect_timeout=2
)


def publish_event(tx) -> None:
    """Dépose la vente dans Redis. Une vente ne doit jamais échouer si Redis est arrêté."""
    event = {
        "event": "transaction_recorded",
        "id": tx.id,
        "product": tx.product,
        "quantity": tx.quantity,
        "amount": round(tx.quantity * tx.unit_price, 2),
        "sold_at": tx.sold_at.isoformat(),
    }
    try:
        redis_client.rpush(QUEUE, json.dumps(event))
    except redis.RedisError as exc:
        print(f"Could not publish event: {exc}", flush=True)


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
    publish_event(tx)
    return tx


@app.get("/transactions", response_model=List[Transaction])
def list_transactions():
    return transactions
