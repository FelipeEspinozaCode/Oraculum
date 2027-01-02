class BillingError(Exception):
    """Error base del dominio de créditos y pagos."""


class InvalidBillingInput(BillingError):
    pass


class PaymentProviderUnavailable(BillingError):
    pass


class PaymentProviderError(BillingError):
    pass


class UnknownCreditPack(BillingError):
    pass


class InsufficientCredits(BillingError):
    pass


class IdempotencyConflict(BillingError):
    pass


class ReservationNotFound(BillingError):
    pass


class InvalidReservationState(BillingError):
    pass


class WebhookVerificationError(BillingError):
    pass


class WebhookEventRejected(BillingError):
    pass


class PaymentOrderNotFound(BillingError):
    pass


class PaymentOrderMismatch(BillingError):
    pass
