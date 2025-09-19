from pydantic import BaseModel, HttpUrl
from typing import Optional


class BankParams(BaseModel):
    account_holder: str
    account_number: str
    ifsc_code: str
    bank_name: str
    bank_state: str
    bank_city: str


class CustomerParams(BaseModel):
    email: str
    first_name: str
    phone: str


class InnerParams(BaseModel):
    customer: CustomerParams
    bank_account: BankParams


class PayoutInfo(BaseModel):
    gateway_amount: int
    gateway_currency: str
    product: str
    token: str
    merchant_private_key: str


class SettingsInfo(BaseModel):
    merchant_id: int #OK ????
    private_key: str
    public_key: str


class PayoutRequest(BaseModel):
    params: InnerParams
    payment: PayoutInfo
    settings: SettingsInfo
    processing_url: HttpUrl
    method_name: Optional[str]

