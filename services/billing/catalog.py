from dataclasses import dataclass


@dataclass(frozen=True)
class CreditPack:
    id: str
    name: str
    credits: int
    amount_minor: int
    currency: str


# El catálogo es la única fuente de precios y créditos. El frontend nunca envía
# importes ni cantidades: solo el identificador del pack.
CREDIT_PACKS: tuple[CreditPack, ...] = (
    CreditPack(
        id="starter",
        name="Trío inicial",
        credits=3,
        amount_minor=499,
        currency="EUR",
    ),
    CreditPack(
        id="circle",
        name="Círculo de siete",
        credits=7,
        amount_minor=999,
        currency="EUR",
    ),
    CreditPack(
        id="oracle",
        name="Oráculo completo",
        credits=15,
        amount_minor=1999,
        currency="EUR",
    ),
)

CREDIT_PACKS_BY_ID: dict[str, CreditPack] = {pack.id: pack for pack in CREDIT_PACKS}
