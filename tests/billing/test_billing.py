import json
import os
import subprocess
import sys
from pathlib import Path
from threading import Barrier, Thread

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from api.billing.routes import get_payment_provider_dependency
from api.main import app
from infrastructure.config import settings
from infrastructure.db.models.billing_model import (
    CreditLedgerEntryModel,
    CreditReservationModel,
    CreditWalletModel,
    PaymentOrderModel,
    WebhookEventModel,
)
from infrastructure.db.models.user_model import UserModel
from services.billing.catalog import CREDIT_PACKS_BY_ID
from services.billing.checkout import process_webhook_event
from services.billing.exceptions import (
    IdempotencyConflict,
    InsufficientCredits,
    InvalidReservationState,
    PaymentProviderUnavailable,
    WebhookEventRejected,
    WebhookVerificationError,
)
from services.billing.ledger import CreditLedgerService
from services.billing.provider import (
    ProviderCheckout,
    UnconfiguredPaymentProvider,
    VerifiedWebhookEvent,
    get_payment_provider,
)

SECRET_KEY = "9f3c7a1e5b2d4f608a1c3e5f7b9d2a4c6e8f0a2b4c6d8e0f1a3b5c7d9e0f2a4b"


@pytest.fixture()
def test_user(db_session):
    existing = db_session.get(UserModel, "test_user")
    if existing is None:
        db_session.add(
            UserModel(
                id="test_user",
                username="test_user",
                hashed_password="not-used",
            )
        )
        db_session.commit()
    return "test_user"


class FakeProvider:
    name = "fake"
    configured = True

    def __init__(self):
        self.checkout_requests = []

    def create_checkout(self, request):
        self.checkout_requests.append(request)
        return ProviderCheckout(
            provider_session_id=f"fake_session_{request.order_id}",
            checkout_url=f"https://pay.example/checkout/{request.order_id}",
        )

    def verify_webhook(self, headers, body):
        if headers.get("x-fake-signature") != "valid":
            raise WebhookVerificationError("firma inválida")
        data = json.loads(body.decode("utf-8"))
        return VerifiedWebhookEvent(**data)


@pytest.fixture()
def fake_provider():
    provider = FakeProvider()
    app.dependency_overrides[get_payment_provider_dependency] = lambda: provider
    try:
        yield provider
    finally:
        app.dependency_overrides.pop(get_payment_provider_dependency, None)


def _create_user(db_session, user_id="user-1"):
    db_session.add(
        UserModel(
            id=user_id,
            username=f"name_{user_id}",
            hashed_password="not-used",
        )
    )
    db_session.commit()


def _create_paid_order(db_session, user_id="user-1", pack_id="starter"):
    pack = CREDIT_PACKS_BY_ID[pack_id]
    order = PaymentOrderModel(
        id="order-1",
        user_id=user_id,
        pack_id=pack.id,
        credits=pack.credits,
        amount_minor=pack.amount_minor,
        currency=pack.currency,
        idempotency_key="checkout-order-1",
        status="pending",
        provider="fake",
        provider_session_id="fake_session_order-1",
        checkout_url="https://pay.example/checkout/order-1",
    )
    db_session.add(order)
    db_session.commit()
    return order, pack


def _paid_event(order, pack, event_id="evt_1", **overrides):
    payload = {
        "provider_event_id": event_id,
        "event_type": "payment.succeeded",
        "status": "paid",
        "provider_session_id": order.provider_session_id,
        "order_id": order.id,
        "user_id": order.user_id,
        "amount_minor": pack.amount_minor,
        "currency": pack.currency,
    }
    payload.update(overrides)
    return VerifiedWebhookEvent(**payload)


def _post_webhook(client, payload, signature="valid"):
    return client.post(
        "/api/v1/billing/webhook",
        content=json.dumps(payload).encode("utf-8"),
        headers={
            "content-type": "application/json",
            "x-fake-signature": signature,
        },
    )


def test_provider_is_fail_closed_when_unconfigured(monkeypatch):
    monkeypatch.setattr(settings, "PAYMENTS_PROVIDER", "")
    provider = get_payment_provider()
    assert isinstance(provider, UnconfiguredPaymentProvider)
    assert provider.configured is False

    with pytest.raises(PaymentProviderUnavailable):
        provider.create_checkout(None)

    monkeypatch.setattr(settings, "PAYMENTS_PROVIDER", "unknown_gateway")
    assert isinstance(get_payment_provider(), UnconfiguredPaymentProvider)
    assert get_payment_provider().configured is False


def test_checkout_returns_503_without_provider_and_creates_nothing(
    auth_client, db_session, test_user, monkeypatch
):
    monkeypatch.setattr(settings, "PAYMENTS_PROVIDER", "")

    response = auth_client.post(
        "/api/v1/billing/checkout",
        json={"pack_id": "starter"},
        headers={"Idempotency-Key": "checkout-no-provider"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Pagos no disponibles"
    assert db_session.scalar(select(func.count()).select_from(PaymentOrderModel)) == 0
    assert db_session.scalar(select(func.count()).select_from(CreditLedgerEntryModel)) == 0
    assert db_session.scalar(select(func.count()).select_from(CreditWalletModel)) == 0


def test_webhook_returns_404_without_provider_and_creates_nothing(
    client, db_session, monkeypatch
):
    monkeypatch.setattr(settings, "PAYMENTS_PROVIDER", "")

    response = client.post(
        "/api/v1/billing/webhook",
        content=b'{"fake":"event"}',
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Webhook desconocido"
    assert db_session.scalar(select(func.count()).select_from(WebhookEventModel)) == 0
    assert db_session.scalar(select(func.count()).select_from(CreditLedgerEntryModel)) == 0


def test_balance_and_packs_are_read_only_endpoints(auth_client, test_user):
    balance = auth_client.get("/api/v1/credits/balance")
    assert balance.status_code == 200
    assert balance.json() == {"balance": 0}

    packs = auth_client.get("/api/v1/credits/packs")
    assert packs.status_code == 200
    items = packs.json()["items"]
    assert [item["id"] for item in items] == ["starter", "circle", "oracle"]
    assert items[0]["credits"] == 3
    assert items[0]["amount_minor"] == 499
    assert "price" in items[0] or "amount_minor" in items[0]


def test_checkout_uses_backend_catalog_and_is_idempotent(
    auth_client, db_session, test_user, fake_provider
):
    rejected = auth_client.post(
        "/api/v1/billing/checkout",
        json={"pack_id": "starter", "credits": 999, "amount_minor": 1},
        headers={"Idempotency-Key": "checkout-extra-fields"},
    )
    assert rejected.status_code == 422

    first = auth_client.post(
        "/api/v1/billing/checkout",
        json={"pack_id": "starter"},
        headers={"Idempotency-Key": "checkout-key-1"},
    )
    assert first.status_code == 201, first.text
    first_payload = first.json()
    assert first_payload["checkout_url"].startswith("https://pay.example/checkout/")
    assert first_payload["status"] == "pending"

    order = db_session.get(PaymentOrderModel, first_payload["order_id"])
    assert order is not None
    assert order.credits == CREDIT_PACKS_BY_ID["starter"].credits
    assert order.amount_minor == CREDIT_PACKS_BY_ID["starter"].amount_minor
    assert order.currency == "EUR"
    assert len(fake_provider.checkout_requests) == 1

    replay = auth_client.post(
        "/api/v1/billing/checkout",
        json={"pack_id": "starter"},
        headers={"Idempotency-Key": "checkout-key-1"},
    )
    assert replay.status_code == 201
    assert replay.json()["order_id"] == first_payload["order_id"]
    assert len(fake_provider.checkout_requests) == 1
    assert db_session.scalar(select(func.count()).select_from(PaymentOrderModel)) == 1

    conflict = auth_client.post(
        "/api/v1/billing/checkout",
        json={"pack_id": "oracle"},
        headers={"Idempotency-Key": "checkout-key-1"},
    )
    assert conflict.status_code == 409

    unknown = auth_client.post(
        "/api/v1/billing/checkout",
        json={"pack_id": "does-not-exist"},
        headers={"Idempotency-Key": "checkout-key-2"},
    )
    assert unknown.status_code == 404


def test_webhook_processes_once_rejects_mismatch_and_ignores_duplicates(
    auth_client, client, db_session, test_user, fake_provider
):
    checkout = auth_client.post(
        "/api/v1/billing/checkout",
        json={"pack_id": "starter"},
        headers={"Idempotency-Key": "webhook-order-1"},
    )
    assert checkout.status_code == 201
    order_id = checkout.json()["order_id"]
    order = db_session.get(PaymentOrderModel, order_id)
    pack = CREDIT_PACKS_BY_ID["starter"]
    valid_event = _paid_event(order, pack, event_id="evt-1")

    invalid_signature = _post_webhook(
        client,
        {
            "provider_event_id": "evt-unsigned",
            "event_type": "payment.succeeded",
            "status": "paid",
            "provider_session_id": order.provider_session_id,
            "order_id": order.id,
            "amount_minor": pack.amount_minor,
            "currency": pack.currency,
        },
        signature="invalid",
    )
    assert invalid_signature.status_code == 400
    assert CreditLedgerService(db_session).get_balance("test_user") == 0

    mismatch = _post_webhook(
        client,
        {
            "provider_event_id": "evt-wrong-amount",
            "event_type": "payment.succeeded",
            "status": "paid",
            "provider_session_id": order.provider_session_id,
            "order_id": order.id,
            "amount_minor": pack.amount_minor - 1,
            "currency": pack.currency,
        },
    )
    assert mismatch.status_code == 400
    assert CreditLedgerService(db_session).get_balance("test_user") == 0
    db_session.refresh(order)
    assert order.status == "pending"

    success = _post_webhook(
        client,
        valid_event.__dict__,
    )
    assert success.status_code == 200
    db_session.refresh(order)
    assert order.status == "paid"
    assert CreditLedgerService(db_session).get_balance("test_user") == pack.credits
    assert db_session.scalar(select(func.count()).select_from(WebhookEventModel)) == 1
    grant_entries = db_session.scalars(
        select(CreditLedgerEntryModel).where(
            CreditLedgerEntryModel.entry_type == "grant"
        )
    ).all()
    assert len(grant_entries) == 1
    assert grant_entries[0].idempotency_key == f"purchase:{order.id}"

    duplicate = _post_webhook(client, valid_event.__dict__)
    assert duplicate.status_code == 200
    assert CreditLedgerService(db_session).get_balance("test_user") == pack.credits
    assert db_session.scalar(select(func.count()).select_from(WebhookEventModel)) == 1

    another_paid_event = _post_webhook(
        client,
        {**valid_event.__dict__, "provider_event_id": "evt-2"},
    )
    assert another_paid_event.status_code == 200
    assert CreditLedgerService(db_session).get_balance("test_user") == pack.credits
    assert db_session.scalar(select(func.count()).select_from(WebhookEventModel)) == 2

    unknown_order = _post_webhook(
        client,
        {
            "provider_event_id": "evt-unknown-order",
            "event_type": "payment.succeeded",
            "status": "paid",
            "provider_session_id": "missing-session",
            "order_id": "missing-order",
            "amount_minor": pack.amount_minor,
            "currency": pack.currency,
        },
    )
    assert unknown_order.status_code == 400
    assert CreditLedgerService(db_session).get_balance("test_user") == pack.credits


def test_webhook_service_rejects_unsupported_status_without_side_effects(db_session):
    _create_user(db_session)
    order, pack = _create_paid_order(db_session)
    event = _paid_event(order, pack, event_id="evt-invalid-status", status="weird")

    with pytest.raises(WebhookEventRejected):
        process_webhook_event(
            db_session,
            provider_name="fake",
            event=event,
            payload_hash="0" * 64,
        )

    db_session.rollback()
    assert db_session.get(PaymentOrderModel, order.id).status == "pending"
    assert CreditLedgerService(db_session).get_balance("user-1") == 0
    assert db_session.scalar(select(func.count()).select_from(WebhookEventModel)) == 0


def test_ledger_grant_reserve_settle_and_release_are_idempotent(db_session):
    _create_user(db_session)
    ledger = CreditLedgerService(db_session)

    entry = ledger.grant_credits("user-1", 5, "grant-1")
    replay = ledger.grant_credits("user-1", 5, "grant-1")
    assert replay.id == entry.id
    assert ledger.get_balance("user-1") == 5

    with pytest.raises(IdempotencyConflict):
        ledger.grant_credits("user-1", 6, "grant-1")

    reservation = ledger.reserve_credits("user-1", 2, "reserve-1")
    replay_reservation = ledger.reserve_credits("user-1", 2, "reserve-1")
    assert replay_reservation.id == reservation.id
    assert ledger.get_balance("user-1") == 3

    with pytest.raises(InsufficientCredits):
        ledger.reserve_credits("user-1", 4, "reserve-too-much")

    with pytest.raises(IdempotencyConflict):
        ledger.reserve_credits("user-1", 3, "reserve-1")

    settled = ledger.settle_reservation(reservation.id)
    assert settled.status == "settled"
    assert ledger.settle_reservation(reservation.id).status == "settled"
    assert ledger.get_balance("user-1") == 3
    with pytest.raises(InvalidReservationState):
        ledger.release_reservation(reservation.id)

    failed = ledger.reserve_credits("user-1", 2, "reserve-2")
    assert ledger.get_balance("user-1") == 1
    released = ledger.release_reservation(failed.id)
    assert released.status == "released"
    assert ledger.release_reservation(failed.id).status == "released"
    assert ledger.get_balance("user-1") == 3
    with pytest.raises(InvalidReservationState):
        ledger.settle_reservation(failed.id)

    retry_after_failure = ledger.reserve_credits("user-1", 2, "reserve-3")
    ledger.settle_reservation(retry_after_failure.id)
    assert ledger.get_balance("user-1") == 1

    entries = db_session.scalars(
        select(CreditLedgerEntryModel).order_by(CreditLedgerEntryModel.id)
    ).all()
    assert [item.entry_type for item in entries] == [
        "grant",
        "reserve",
        "settle",
        "reserve",
        "release",
        "reserve",
        "settle",
    ]
    assert sorted(item.idempotency_key for item in entries) == sorted(
        [
            "grant-1",
            f"reserve:{reservation.id}",
            f"settle:{reservation.id}",
            f"reserve:{failed.id}",
            f"release:{failed.id}",
            f"reserve:{retry_after_failure.id}",
            f"settle:{retry_after_failure.id}",
        ]
    )


def test_reservations_are_atomic_across_sessions(tmp_path):
    db_path = tmp_path / "atomic.sqlite3"
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

    from infrastructure.db.database import Base

    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    setup = SessionLocal()
    try:
        _create_user(setup)
        CreditLedgerService(setup).grant_credits("user-1", 1, "atomic-grant")
    finally:
        setup.close()

    barrier = Barrier(2)
    results = []

    def attempt(key):
        session = SessionLocal()
        try:
            barrier.wait()
            CreditLedgerService(session).reserve_credits("user-1", 1, key)
            results.append((key, "reserved"))
        except InsufficientCredits:
            results.append((key, "insufficient"))
        finally:
            session.close()

    threads = [
        Thread(target=attempt, args=("atomic-a",)),
        Thread(target=attempt, args=("atomic-b",)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(result for _, result in results) == ["insufficient", "reserved"]
    verify = SessionLocal()
    try:
        assert CreditLedgerService(verify).get_balance("user-1") == 0
        assert verify.scalar(select(func.count()).select_from(CreditReservationModel)) == 1
    finally:
        verify.close()
        engine.dispose()


def test_alembic_migration_persists_ledger_across_connections(tmp_path):
    root = Path(__file__).resolve().parents[2]
    db_path = tmp_path / "migrated.sqlite3"
    env = os.environ.copy()
    env["ORACULUM_DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    env["ORACULUM_SECRET_KEY"] = SECRET_KEY
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr

    url = f"sqlite:///{db_path.as_posix()}"
    first_engine = create_engine(url, connect_args={"check_same_thread": False})
    FirstSession = sessionmaker(bind=first_engine)
    first = FirstSession()
    first.add(
        UserModel(id="migrated-user", username="migrated", hashed_password="not-used")
    )
    first.commit()
    ledger = CreditLedgerService(first)
    ledger.grant_credits("migrated-user", 3, "migration-grant")
    reservation = ledger.reserve_credits("migrated-user", 1, "migration-reserve")
    ledger.settle_reservation(reservation.id)
    first.close()
    first_engine.dispose()

    second_engine = create_engine(url, connect_args={"check_same_thread": False})
    SecondSession = sessionmaker(bind=second_engine)
    second = SecondSession()
    try:
        assert CreditLedgerService(second).get_balance("migrated-user") == 2
        entries = second.scalars(
            select(CreditLedgerEntryModel).order_by(CreditLedgerEntryModel.id)
        ).all()
        assert [entry.entry_type for entry in entries] == [
            "grant",
            "reserve",
            "settle",
        ]
        tables = set(
            second.connection().exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).scalars()
        )
        assert {
            "credit_wallets",
            "credit_reservations",
            "credit_ledger_entries",
            "payment_orders",
            "webhook_events",
        }.issubset(tables)
    finally:
        second.close()
        second_engine.dispose()
