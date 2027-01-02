from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Protocol

from infrastructure.config import settings
from services.billing.exceptions import (
    PaymentProviderUnavailable,
    WebhookVerificationError,
)


@dataclass(frozen=True)
class CheckoutRequest:
    order_id: str
    user_id: str
    pack_id: str
    credits: int
    amount_minor: int
    currency: str
    idempotency_key: str


@dataclass(frozen=True)
class ProviderCheckout:
    provider_session_id: str
    checkout_url: str


@dataclass(frozen=True)
class VerifiedWebhookEvent:
    provider_event_id: str
    event_type: str
    status: str
    provider_session_id: str | None = None
    order_id: str | None = None
    user_id: str | None = None
    amount_minor: int | None = None
    currency: str | None = None


class PaymentProvider(Protocol):
    """Contrato mínimo de una pasarela de pago alojada.

    Los adaptadores reales deben verificar la firma sobre el cuerpo original y
    normalizar el evento a ``VerifiedWebhookEvent``. Ninguna ruta conoce SDK,
    cabeceras de firma ni nombres de eventos del proveedor.
    """

    name: str
    configured: bool

    def create_checkout(self, request: CheckoutRequest) -> ProviderCheckout: ...

    def verify_webhook(
        self, headers: Mapping[str, str], body: bytes
    ) -> VerifiedWebhookEvent: ...


class UnconfiguredPaymentProvider:
    """Adaptador fail-closed: no permite checkout ni webhooks."""

    configured = False

    def __init__(self, name: str = "unconfigured"):
        self.name = name or "unconfigured"

    def create_checkout(self, request: CheckoutRequest) -> ProviderCheckout:
        raise PaymentProviderUnavailable("Pagos no disponibles.")

    def verify_webhook(
        self, headers: Mapping[str, str], body: bytes
    ) -> VerifiedWebhookEvent:
        raise WebhookVerificationError("Webhook no disponible.")


# Vacío a propósito: todavía no hay proveedor elegido. Cualquier nombre
# desconocido también resuelve al adaptador no configurado (fail-closed).
_PAYMENT_PROVIDER_ADAPTERS: dict[str, PaymentProvider] = {}


def get_payment_provider(configured_name: str | None = None) -> PaymentProvider:
    raw_name = (
        configured_name
        if configured_name is not None
        else getattr(settings, "PAYMENTS_PROVIDER", "")
    )
    name = (raw_name or "").strip().lower()
    if not name or name in {"none", "disabled", "unconfigured"}:
        return UnconfiguredPaymentProvider(name or "unconfigured")
    adapter = _PAYMENT_PROVIDER_ADAPTERS.get(name)
    if adapter is None:
        return UnconfiguredPaymentProvider(name)
    return adapter
