from pydantic import BaseModel


class StatusParams(BaseModel):
    token: str
    operation_type: str
    gateway_currency: str


class SettingsInfo(BaseModel):
    merchant_id: int
    merchant_key: str
    private_key: str
    public_key: str


class GatewayStatus(BaseModel):
    settings: SettingsInfo
    payment: StatusParams
    method_name: str

