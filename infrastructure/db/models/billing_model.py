from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from infrastructure.db.database import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class CreditWalletModel(Base):
    __tablename__ = "credit_wallets"
    __table_args__ = (
        CheckConstraint("balance >= 0", name="ck_credit_wallets_balance_nonnegative"),
    )

    user_id = Column(
        String, ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True
    )
    balance = Column(Integer, nullable=False, default=0, server_default="0")
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class CreditReservationModel(Base):
    __tablename__ = "credit_reservations"
    __table_args__ = (
        UniqueConstraint(
            "idempotency_key", name="uq_credit_reservations_idempotency_key"
        ),
        CheckConstraint("amount > 0", name="ck_credit_reservations_amount_positive"),
        CheckConstraint(
            "status IN ('reserved', 'settled', 'released')",
            name="ck_credit_reservations_status",
        ),
    )

    id = Column(String, primary_key=True)
    user_id = Column(
        String, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    amount = Column(Integer, nullable=False)
    status = Column(String(16), nullable=False, default="reserved")
    idempotency_key = Column(String(128), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class CreditLedgerEntryModel(Base):
    __tablename__ = "credit_ledger_entries"
    __table_args__ = (
        UniqueConstraint(
            "idempotency_key", name="uq_credit_ledger_entries_idempotency_key"
        ),
        CheckConstraint("idempotency_key <> ''", name="ck_ledger_idempotency_not_empty"),
        CheckConstraint("balance_after >= 0", name="ck_ledger_balance_after_nonnegative"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(
        String, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    entry_type = Column(String(16), nullable=False)
    amount = Column(Integer, nullable=False)
    balance_after = Column(Integer, nullable=False)
    idempotency_key = Column(String(128), nullable=False)
    reservation_id = Column(
        String, ForeignKey("credit_reservations.id", ondelete="RESTRICT"), nullable=True
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class PaymentOrderModel(Base):
    __tablename__ = "payment_orders"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_payment_orders_idempotency_key"),
        UniqueConstraint(
            "provider_session_id", name="uq_payment_orders_provider_session_id"
        ),
        CheckConstraint("credits > 0", name="ck_payment_orders_credits_positive"),
        CheckConstraint(
            "amount_minor > 0", name="ck_payment_orders_amount_positive"
        ),
        CheckConstraint(
            "status IN ('pending', 'paid', 'failed', 'cancelled', 'expired')",
            name="ck_payment_orders_status",
        ),
    )

    id = Column(String, primary_key=True)
    user_id = Column(
        String, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    pack_id = Column(String(50), nullable=False)
    credits = Column(Integer, nullable=False)
    amount_minor = Column(Integer, nullable=False)
    currency = Column(String(3), nullable=False)
    idempotency_key = Column(String(128), nullable=False)
    status = Column(String(16), nullable=False, default="pending")
    provider = Column(String(50), nullable=True)
    provider_session_id = Column(String(255), nullable=True)
    checkout_url = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class WebhookEventModel(Base):
    __tablename__ = "webhook_events"
    __table_args__ = (
        UniqueConstraint(
            "provider",
            "provider_event_id",
            name="uq_webhook_events_provider_event",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    provider = Column(String(50), nullable=False)
    provider_event_id = Column(String(255), nullable=False)
    event_type = Column(String(100), nullable=False)
    payload_hash = Column(String(64), nullable=False)
    status = Column(String(16), nullable=False, default="processed")
    payment_order_id = Column(
        String, ForeignKey("payment_orders.id", ondelete="RESTRICT"), nullable=True
    )
    received_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    processed_at = Column(DateTime(timezone=True), nullable=True)
