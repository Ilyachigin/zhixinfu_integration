from fastapi import APIRouter, Depends

from schemas.payment import PaymentRequest
from schemas.payout import PayoutRequest
from schemas.callback import GatewayCallback
from schemas.status import GatewayStatus
from gateway.handler import (
    handle_pay,
    handle_status,
    handle_callback,
    handle_payout
)

router = APIRouter()


@router.post("/pay")
async def pay(data: PaymentRequest):
    return await handle_pay(data)


@router.post("/payout")
async def payout(data: PayoutRequest):
    return await handle_payout(data)


@router.post("/status")
async def status(data: GatewayStatus):
    return await handle_status(data)


@router.post("/callback")
async def callback(data: GatewayCallback = Depends(GatewayCallback.as_form)):
    print(data) #TEMP!!!
    return await handle_callback(data)

