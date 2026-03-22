import uuid
import logging
from datetime import datetime
from decimal import Decimal
from fastapi import FastAPI, HTTPException, Depends, Security
from fastapi.security.api_key import APIKeyHeader
from sqlalchemy import (
    create_engine, Column, String, Numeric,
    DateTime, ForeignKey, Enum, func
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from typing import cast                        


logging.basicConfig(
    filename="transactions.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

DATABASE_URL = "sqlite:///./escrow.db"

engine = create_engine(
    DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class EscrowWallet(Base):
    __tablename__ = "escrow_wallet"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id = Column(String, unique=True, nullable=False)
    balance = Column(Numeric(10, 2), default=Decimal("0.00"))
    status = Column(
        Enum("pending", "released", "refunded", name="escrow_status"),
        default="pending"
    )
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Ledger(Base):
    __tablename__ = "ledger"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    escrow_wallet_id = Column(String, ForeignKey("escrow_wallet.id"))
    amount = Column(Numeric(10, 2), nullable=False)
    entry_type = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

API_KEY_NAME = "access_token"
API_KEY = "Espanha123"

api_key_header = APIKeyHeader(name=API_KEY_NAME)

def get_api_key(api_key: str = Security(api_key_header)):
    if api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Chave de API inválida")
    return api_key

app = FastAPI(title="Sistema de Escrow Seguro")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.post("/escrow/hold")
def hold_funds(order_id: str, amount: float, db: Session = Depends(get_db)):
    value = Decimal(str(amount))

    wallet = EscrowWallet(order_id=order_id, balance=value)
    db.add(wallet)
    db.flush()

    db.add(Ledger(
        escrow_wallet_id=wallet.id,
        amount=value,
        entry_type="deposit"
    ))

    db.commit()
    return {"status": "success", "wallet_id": wallet.id}

@app.post("/escrow/release/{order_id}")
def release_funds(
    order_id: str,
    db: Session = Depends(get_db),
    _: str = Depends(get_api_key)
):
    wallet = db.query(EscrowWallet)\
        .filter(EscrowWallet.order_id == order_id)\
        .with_for_update().first()
    
    if not wallet:
       raise HTTPException(404, "Carteira não encontrada")

    wallet = cast(EscrowWallet, wallet)

    if "wallet.status" != "pending":
       raise HTTPException(400, "Escrow já processado")

    released = Decimal("wallet.balance")

    wallet = balance = Decimal("0.00")
    wallet= status = "released"

    return {"status": "released", "amount": float(released)}

    db.add(Ledger(
        escrow_wallet_id=wallet.id,
        amount=-wallet.balance,
        entry_type="payout"
    ))

    db.commit()
    logging.info(f"RELEASE: {order_id} - R$ {released}")

    return {"status": "released", "amount": float(released)}

@app.post("/escrow/refund/{order_id}")
def refund_funds(
    order_id: str,
    db: Session = Depends(get_db),
    _: str = Depends(get_api_key)
):
    wallet = db.query(EscrowWallet)\
        .filter(EscrowWallet.order_id == order_id)\
        .with_for_update().first()

    if not wallet:
        raise HTTPException(404, "Carteira não encontrada")

    if ("wallet.status") != "pending":
        raise HTTPException(400, f"Status atual: {wallet.status}")

    amount = wallet.balance

    db.add(Ledger(
        escrow_wallet_id=wallet.id,
        amount=-amount,
        entry_type="refund"
    ))

    wallet= balance = Decimal("0.00")
    wallet= status = "refunded"

    db.commit()
    logging.info(f"REFUND: {order_id} - R$ {"amount"}")

    return {"status": "refunded", "amount": float("amount")}

@app.get("/escrow/reconcile")
def reconcile(
    db: Session = Depends(get_db),
    _: str = Depends(get_api_key)
):
    wallets = db.query(EscrowWallet).all()
    inconsistencies = []

    for wallet in wallets:
        ledger_sum = db.query(
            func.coalesce(func.sum(Ledger.amount), 0)
        ).filter(
            Ledger.escrow_wallet_id == wallet.id
        ).scalar()

        if wallet.balance != ledger_sum:
            inconsistencies.append({
                "order_id": wallet.order_id,
                "wallet_balance": float("wallet.balance"),
                "ledger_sum": float(ledger_sum)
            })

    if inconsistencies:
        return {"status": "alert", "data": inconsistencies}

    return {"status": "ok"}
