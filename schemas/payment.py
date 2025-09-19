from pydantic import BaseModel, HttpUrl
from typing import Optional


class CustomerParams(BaseModel):
    email: str
    first_name: str
    phone: str
    ip: str


class InnerParams(BaseModel):
    customer: CustomerParams


class PaymentInfo(BaseModel):
    gateway_amount: int
    gateway_currency: str
    product: str
    token: str
    merchant_private_key: str


class SettingsInfo(BaseModel):
    pay_type: int
    bank_code: str
    merchant_id: int
    merchant_key: str


class PaymentRequest(BaseModel):
    params: InnerParams
    payment: PaymentInfo
    settings: SettingsInfo
    processing_url: HttpUrl
    method_name: Optional[str]
