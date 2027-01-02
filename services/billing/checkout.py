from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from infrastructure.db.models.billing_model import (
    PaymentOrderModel,
    WebhookEventModel,
)
from services.billing.catalog import CREDIT_PACKS_BY_ID
from services.billing.exceptions import (
    IdempotencyConflict,
    PaymentOrderMismatch,
    PaymentOrderNotFound,
    PaymentProviderError,
    PaymentProviderUnavailable,
    UnknownCreditPack,
    WebhookEventRejected,
)
from services.billing.ledger import CreditLedgerService
from services.billing.provider import (
    CheckoutRequest,
    PaymentProvider,
    VerifiedWebhookEvent,
)
from services.billing.validation import validate_idempotency_key

_NON_PAID_STATUSES = {"failed", "cancelled", "expired"}


def _utcnow() -> datetime:
    return datetime.now(UTC)


def create_checkout_order(
    db: Session,
    *,
    user_id: str,
    pack_id: str,
    idempotency_key: str,
    provider: PaymentProvider,
) -> PaymentOrderModel:
    """Crea una orden de pago con precio y créditos definidos por el backend."""
    key = validate_idempotency_key(idempotency_key)
    pack = CREDIT_PACKS_BY_ID.get(pack_id)
    if pack is None:
        raise UnknownCreditPack("Pack de créditos desconocido.")

    existing = db.scalar(
        select(PaymentOrderModel).where(PaymentOrderModel.idempotency_key == key)
    )
    if existing is not None:
        if existing.user_id != user_id or existing.pack_id != pack.id:
            raise IdempotencyConflict(
                "La clave de idempotencia ya se usó con otros parámetros."
            )
        return existing

    if not getattr(provider, "configured", False):
        raise PaymentProviderUnavailable("Pagos no disponibles.")

    order_id = str(uuid.uuid4())
    checkout_request = CheckoutRequest(
        order_id=order_id,
        user_id=user_id,
        pack_id=pack.id,
        credits=pack.credits,
        amount_minor=pack.amount_minor,
        currency=pack.currency,
        idempotency_key=key,
    )
    try:
        provider_checkout = provider.create_checkout(checkout_request)
    except PaymentProviderUnavailable:
        raise
    except Exception as exc:
        raise PaymentProviderError("No se pudo iniciar el pago.") from exc

    if (
        not provider_checkout.provider_session_id
        or not provider_checkout.checkout_url
    ):
        raise PaymentProviderError("La pasarela devolvió una sesión incompleta.")

    now = _utcnow()
    order = PaymentOrderModel(
        id=order_id,
        user_id=user_id,
        pack_id=pack.id,
        credits=pack.credits,
        amount_minor=pack.amount_minor,
        currency=pack.currency,
        idempotency_key=key,
        status="pending",
        provider=provider.name,
        provider_session_id=provider_checkout.provider_session_id,
        checkout_url=provider_checkout.checkout_url,
        created_at=now,
        updated_at=now,
    )
    try:
        db.add(order)
        db.commit()
        db.refresh(order)
        return order
    except IntegrityError as exc:
        db.rollback()
        existing = db.scalar(
            select(PaymentOrderModel).where(PaymentOrderModel.idempotency_key == key)
        )
        if existing is not None:
            if existing.user_id != user_id or existing.pack_id != pack.id:
                raise IdempotencyConflict(
                    "La clave de idempotencia ya se usó con otros parámetros."
                )
            return existing
        raise IdempotencyConflict(
            "No se pudo crear una sesión de checkout única."
        ) from exc
    except Exception:
        db.rollback()
        raise


def _resolve_order(
    db: Session, provider_name: str, event: VerifiedWebhookEvent
) -> PaymentOrderModel:
    by_id = (
        db.get(PaymentOrderModel, event.order_id) if event.order_id else None
    )
    by_session = (
        db.scalar(
            select(PaymentOrderModel).where(
                PaymentOrderModel.provider_session_id == event.provider_session_id
            )
        )
        if event.provider_session_id
        else None
    )

    if event.order_id and event.provider_session_id:
        if (
            by_id is None
            or by_session is None
            or by_id.id != by_session.id
        ):
            raise PaymentOrderMismatch("El evento no corresponde a la orden local.")
        order = by_id
    elif by_id is not None:
        order = by_id
    elif by_session is not None:
        order = by_session
    else:
        raise PaymentOrderNotFound("Pago no encontrado.")

    if order.provider and order.provider != provider_name:
        raise PaymentOrderMismatch("La pasarela no coincide con la orden.")
    if event.provider_session_id and order.provider_session_id != event.provider_session_id:
        raise PaymentOrderMismatch("La sesión de pago no coincide con la orden.")
    if event.amount_minor is not None and event.amount_minor != order.amount_minor:
        raise PaymentOrderMismatch("El importe no coincide con la orden.")
    if (
        event.currency is not None
        and event.currency.upper() != order.currency.upper()
    ):
        raise PaymentOrderMismatch("La moneda no coincide con la orden.")
    if event.user_id is not None and event.user_id != order.user_id:
        raise PaymentOrderMismatch("La cuenta no coincide con la orden.")
    return order


def process_webhook_event(
    db: Session,
    *,
    provider_name: str,
    event: VerifiedWebhookEvent,
    payload_hash: str,
) -> WebhookEventModel:
    """Procesa un evento ya verificado de forma atómica e idempotente.

    - Un evento repetido por identificador no se vuelve a aplicar.
    - Un evento distinto que confirme una orden ya pagada no duplica créditos.
    - Un importe, moneda, cuenta, sesión u orden que no coincide se rechaza sin
      escribir nada.
    """
    provider_name = provider_name.strip().lower()
    if not provider_name:
        raise WebhookEventRejected("Proveedor de webhook inválido.")
    if not event.provider_event_id or not event.event_type:
        raise WebhookEventRejected("Evento de webhook incompleto.")
    if event.status not in {"paid", *_NON_PAID_STATUSES}:
        raise WebhookEventRejected("Estado de evento no soportado.")
    if event.status == "paid" and (
        event.amount_minor is None or event.currency is None
    ):
        raise PaymentOrderMismatch("El evento de pago no incluye importe y moneda.")

    existing = db.scalar(
        select(WebhookEventModel).where(
            WebhookEventModel.provider == provider_name,
            WebhookEventModel.provider_event_id == event.provider_event_id,
        )
    )
    if existing is not None:
        return existing

    order = _resolve_order(db, provider_name, event)
    now = _utcnow()
    try:
        if event.status == "paid":
            if order.status not in {"pending", "paid"}:
                raise PaymentOrderMismatch(
                    "La orden no admite confirmación de pago."
                )
            # kill switch: nunca acreditar sin una orden local válida.
            ledger = CreditLedgerService(db)
            ledger._grant_in_transaction(
                order.user_id, order.credits, f"purchase:{order.id}"
            )
            if order.status == "pending":
                result = db.execute(
                    update(PaymentOrderModel)
                    .where(
                        PaymentOrderModel.id == order.id,
                        PaymentOrderModel.status == "pending",
                    )
                    .values(status="paid", updated_at=now)
                )
                if result.rowcount != 1:
                    fresh = db.get(PaymentOrderModel, order.id)
                    if fresh is None or fresh.status != "paid":
                        raise PaymentOrderMismatch(
                            "La orden cambió de estado durante el pago."
                        )
        elif order.status == "pending":
            db.execute(
                update(PaymentOrderModel)
                .where(
                    PaymentOrderModel.id == order.id,
                    PaymentOrderModel.status == "pending",
                )
                .values(status=event.status, updated_at=now)
            )

        webhook_event = WebhookEventModel(
            provider=provider_name,
            provider_event_id=event.provider_event_id,
            event_type=event.event_type,
            payload_hash=payload_hash,
            status="processed",
            payment_order_id=order.id,
            received_at=now,
            processed_at=now,
        )
        db.add(webhook_event)
        db.commit()
        db.refresh(webhook_event)
        return webhook_event
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(WebhookEventModel).where(
                WebhookEventModel.provider == provider_name,
                WebhookEventModel.provider_event_id == event.provider_event_id,
            )
        )
        if existing is not None:
            return existing
        if event.status == "paid":
            fresh = db.get(PaymentOrderModel, order.id)
            if fresh is not None and fresh.status == "paid":
                concurrent_event = WebhookEventModel(
                    provider=provider_name,
                    provider_event_id=event.provider_event_id,
                    event_type=event.event_type,
                    payload_hash=payload_hash,
                    status="processed",
                    payment_order_id=fresh.id,
                    received_at=_utcnow(),
                    processed_at=_utcnow(),
                )
                try:
                    db.add(concurrent_event)
                    db.commit()
                    db.refresh(concurrent_event)
                    return concurrent_event
                except IntegrityError:
                    db.rollback()
                    existing = db.scalar(
                        select(WebhookEventModel).where(
                            WebhookEventModel.provider == provider_name,
                            WebhookEventModel.provider_event_id
                            == event.provider_event_id,
                        )
                    )
                    if existing is not None:
                        return existing
        raise
    except Exception:
        db.rollback()
        raise
