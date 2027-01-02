from services.billing.exceptions import InvalidBillingInput


def validate_idempotency_key(value: str) -> str:
    if not isinstance(value, str):
        raise InvalidBillingInput("La clave de idempotencia es obligatoria.")
    key = value.strip()
    if not key or len(key) > 128:
        raise InvalidBillingInput("La clave de idempotencia no es válida.")
    return key


def validate_amount(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise InvalidBillingInput("La cantidad de créditos debe ser un entero positivo.")
    return value
