import hashlib

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from api.auth.security import get_current_user
from api.billing.schemas import (
    CheckoutPayload,
    CheckoutResponse,
    CreditBalanceResponse,
    CreditPackResponse,
    CreditPacksResponse,
    WebhookResponse,
)
from infrastructure.db.database import get_db
from services.billing.catalog import CREDIT_PACKS
from services.billing.checkout import create_checkout_order, process_webhook_event
from services.billing.exceptions import (
    IdempotencyConflict,
    InvalidBillingInput,
    PaymentOrderMismatch,
    PaymentOrderNotFound,
    PaymentProviderError,
    PaymentProviderUnavailable,
    UnknownCreditPack,
    WebhookEventRejected,
    WebhookVerificationError,
)
from services.billing.ledger import CreditLedgerService
from services.billing.provider import PaymentProvider, get_payment_provider

router = APIRouter()


def get_payment_provider_dependency() -> PaymentProvider:
    """Punto de inyección para pruebas; en producción siempre falla cerrado."""
    return get_payment_provider()


@router.get("/credits/balance", response_model=CreditBalanceResponse)
def get_credit_balance(
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    balance = CreditLedgerService(db).get_balance(current_user)
    return {"balance": balance}


@router.get("/credits/packs", response_model=CreditPacksResponse)
def get_credit_packs():
    return {
        "items": [
            CreditPackResponse(
                id=pack.id,
                name=pack.name,
                credits=pack.credits,
                amount_minor=pack.amount_minor,
                currency=pack.currency,
            )
            for pack in CREDIT_PACKS
        ]
    }


@router.post("/billing/checkout", status_code=201, response_model=CheckoutResponse)
def create_checkout(
    payload: CheckoutPayload,
    idempotency_key: str = Header(
        ..., alias="Idempotency-Key", min_length=1, max_length=128
    ),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
    provider: PaymentProvider = Depends(get_payment_provider_dependency),
):
    # Fail-closed: sin proveedor configurado no se crea ninguna orden.
    if not getattr(provider, "configured", False):
        raise HTTPException(status_code=503, detail="Pagos no disponibles")

    try:
        order = create_checkout_order(
            db,
            user_id=current_user,
            pack_id=payload.pack_id,
            idempotency_key=idempotency_key,
            provider=provider,
        )
    except PaymentProviderUnavailable:
        raise HTTPException(status_code=503, detail="Pagos no disponibles")
    except UnknownCreditPack:
        raise HTTPException(status_code=404, detail="Pack de créditos desconocido")
    except IdempotencyConflict:
        raise HTTPException(
            status_code=409,
            detail="La clave de idempotencia ya se usó con otros parámetros",
        )
    except InvalidBillingInput:
        raise HTTPException(status_code=400, detail="Solicitud de pago inválida")
    except PaymentProviderError:
        raise HTTPException(status_code=502, detail="No se pudo iniciar el pago")

    return {
        "order_id": order.id,
        "checkout_url": order.checkout_url or "",
        "status": order.status,
    }


@router.post("/billing/webhook", response_model=WebhookResponse)
async def billing_webhook(
    request: Request,
    db: Session = Depends(get_db),
    provider: PaymentProvider = Depends(get_payment_provider_dependency),
):
    # Sin pasarela configurada la ruta no existe para el exterior.
    if not getattr(provider, "configured", False):
        raise HTTPException(status_code=404, detail="Webhook desconocido")

    body = await request.body()
    headers = {key.lower(): value for key, value in request.headers.items()}
    payload_hash = hashlib.sha256(body).hexdigest()

    try:
        event = provider.verify_webhook(headers, body)
        process_webhook_event(
            db,
            provider_name=provider.name,
            event=event,
            payload_hash=payload_hash,
        )
    except (WebhookVerificationError, WebhookEventRejected):
        raise HTTPException(status_code=400, detail="Webhook inválido")
    except (
        PaymentOrderNotFound,
        PaymentOrderMismatch,
        InvalidBillingInput,
        IdempotencyConflict,
    ):
        raise HTTPException(status_code=400, detail="Evento de pago rechazado")
    except PaymentProviderUnavailable:
        raise HTTPException(status_code=404, detail="Webhook desconocido")

    return {"received": True}
