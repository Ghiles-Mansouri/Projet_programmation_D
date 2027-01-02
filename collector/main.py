import json
import os
import time
from datetime import datetime
from typing import List, Optional

import redis
from fastapi import Depends, FastAPI
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import DateTime, Float, Integer, String, create_engine, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

app = FastAPI(title="Collector")

# ---------- Base de données ----------

DB_HOST = os.getenv("DB_HOST")
if DB_HOST:
    user = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")
    name = os.getenv("DB_NAME")
    engine = create_engine(
        f"postgresql+psycopg2://{user}:{password}@{DB_HOST}:5432/{name}",
        pool_pre_ping=True,
    )
else:
    # tests en local sans PostgreSQL : un fichier SQLite
    engine = create_engine(
        "sqlite:///./local.db", connect_args={"check_same_thread": False}
    )

SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


class TransactionRow(Base):
    __tablename__ = "transactions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product: Mapped[str] = mapped_column(String(100))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(Float)
    sold_at: Mapped[datetime] = mapped_column(DateTime, index=True)


def init_db(retries: int = 30) -> None:
    """Crée la table, en attendant que PostgreSQL soit prêt si besoin."""
    for _ in range(retries):
        try:
            Base.metadata.create_all(engine)
            return
        except OperationalError:
            print("Database not ready, retrying in 2 seconds...", flush=True)
            time.sleep(2)
    raise RuntimeError("Database unreachable")


def get_db():
    with SessionLocal() as db:
        yield db


# ---------- Événements Redis (étape 4, ne pas changer) ----------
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


# ---------- Modèles de l'API (validation) ----------
class TransactionIn(BaseModel):
    product: str = Field(min_length=1, max_length=100)
    quantity: int = Field(gt=0, le=100)
    unit_price: float = Field(gt=0)
    sold_at: Optional[datetime] = None


class Transaction(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product: str
    quantity: int
    unit_price: float
    sold_at: datetime


# ---------- Routes ----------
@app.on_event("startup")
def startup():
    init_db()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/transactions", response_model=Transaction, status_code=201)
def create_transaction(t: TransactionIn, db: Session = Depends(get_db)):
    row = TransactionRow(
        product=t.product,
        quantity=t.quantity,
        unit_price=t.unit_price,
        sold_at=t.sold_at or datetime.now(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    tx = Transaction.model_validate(row)
    publish_event(tx)
    return tx


@app.get("/transactions", response_model=List[Transaction])
def list_transactions(db: Session = Depends(get_db)):
    return db.scalars(select(TransactionRow).order_by(TransactionRow.id)).all()
