from pydantic import BaseModel, ConfigDict, Field


class CheckoutPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pack_id: str = Field(..., min_length=1, max_length=50)


class CheckoutResponse(BaseModel):
    order_id: str
    checkout_url: str
    status: str


class CreditBalanceResponse(BaseModel):
    balance: int


class CreditPackResponse(BaseModel):
    id: str
    name: str
    credits: int
    amount_minor: int
    currency: str


class CreditPacksResponse(BaseModel):
    items: list[CreditPackResponse]


class WebhookResponse(BaseModel):
    received: bool
