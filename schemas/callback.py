from pydantic import BaseModel, ConfigDict
from fastapi import Form

class GatewayCallback(BaseModel):
    model_config = ConfigDict(extra='allow')

    merId: str
    merOrdId: str
    signType: str
    signMsg: str
    sysOrdId: str

    tradeStatus: str | None = None
    merOrdAmt: str | None = None
    userIp: str | None = None
    payType: str | None = None
    bankCode: str | None = None
    remark: str | None = None
    respType: str | None = None
    returnUrl: str | None = None
    notifyUrl: str | None = None
    version: str | None = None

    @classmethod
    def as_form(
        cls,
        merId: str = Form(...),
        merOrdId: str = Form(...),
        signType: str = Form(...),
        signMsg: str = Form(...),
        sysOrdId: str = Form(...),
        tradeStatus: str | None = Form(None),
        merOrdAmt: str | None = Form(None),
        userIp: str | None = Form(None),
        payType: str | None = Form(None),
        bankCode: str | None = Form(None),
        remark: str | None = Form(None),
        respType: str | None = Form(None),
        returnUrl: str | None = Form(None),
        notifyUrl: str | None = Form(None),
        version: str | None = Form(None),
    ):
        return cls(
            merId=merId, merOrdId=merOrdId, signType=signType, signMsg=signMsg,
            sysOrdId=sysOrdId, tradeStatus=tradeStatus, merOrdAmt=merOrdAmt,
            userIp=userIp, payType=payType, bankCode=bankCode, remark=remark,
            respType=respType, returnUrl=returnUrl, notifyUrl=notifyUrl,
            version=version
        )