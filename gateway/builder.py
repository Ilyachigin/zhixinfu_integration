from datetime import datetime
from decimal import Decimal
from typing import Dict
import re
import json
import base64

import config

API_VERSION = "v3"
SIGN_TYPE = "MD5"
RESP_TYPE = "02"

API_PAYOUT_VERSION = "v4"
SIGN_PAYOUT_TYPE = "RSA"


def gateway_pay_body(business_data: Dict) -> Dict:
    request_body = business_data.get("payment", {})
    settings_data = business_data.get("settings", {})
    customer_data = business_data.get("params", {}).get("customer", {})
    remark_params = customer_params(customer_data)

    return {
        "merId": settings_data.get("merchant_id"),
        "merOrdId": request_body.get("token"),
        "version": API_VERSION,
        "merOrdAmt": f"{int(request_body.get('gateway_amount')) / 100:.2f}",
        "userIp": customer_data.get("ip"),
        "payType": settings_data.get("pay_type"),
        "bankCode": settings_data.get("bank_code"),
        "remark": remark_params,
        "respType": RESP_TYPE,
        "returnUrl": business_data.get("processing_url"),
        "notifyUrl": f"{config.BASE_URL}/callback",
        "signType": SIGN_TYPE
    }


def gateway_payout_body(business_data: Dict) -> Dict:
    request_body = business_data.get("payment", {})
    settings_data = business_data.get("settings", {})
    customer_data = business_data.get("params", {}).get("customer", {})
    bank_account_data = business_data.get("params", {}).get("bank_account", {})

    payee_details = payee_params(customer_data, bank_account_data)
    return {
        "merId": settings_data.get("merchant_id"),
        "merOrdId": request_body.get("token"),
        "merOrdAmt": f"{int(request_body.get('gateway_amount')) / 100:.2f}",
        "version": API_PAYOUT_VERSION,
        "remark": request_body.get("product"),
        "payeeDetails": payee_details,
        "timeStamp": datetime.now().strftime("%Y%m%d%H%M%S"),
        "signType": SIGN_PAYOUT_TYPE
    }

def gateway_status_body(operation_type: str, business_data: Dict) -> Dict:
    request_body = business_data.get("payment", {})
    settings_data = business_data.get("settings", {})
    if operation_type == "pay":
        sign_type = SIGN_TYPE
    else:
        sign_type = SIGN_PAYOUT_TYPE
    return {
        "merId": settings_data.get("merchant_id"),
        "merOrdId": request_body.get("token"),
        "signType": sign_type,
        "timeStamp": datetime.now().strftime("%Y%m%d%H%M%S")
    }


def gateway_callback_body(data: dict) -> tuple[str | None, dict[str, str | int]]:
    token = data.get("merOrdId")
    status = data.get("tradeStatus")
    sign_type = data.get("tradeStatus")
    if sign_type == SIGN_TYPE:
        operation_type = "pay"
    else:
        operation_type = "payout"

    callback_body = {
        "status": status_mapping(operation_type, status),
        "amount": int(Decimal(data.get("merOrdAmt")) * 100)
    }

    if status == "declined":
        declination_reason = data.get("gatewayDetails", "").get("decline_reason", "")
        callback_body["reason"] = declination_reason.replace("gateway response error: ", "").strip()

    return token, callback_body


def gateway_pay_response(pay_data: dict) -> Dict:
    gateway_response = pay_data.get("response", {})
    processing_url = parse_redirect_url(gateway_response.get("response"))
    token = pay_data.get("body", {}).get("merOrdId")

    if processing_url:
        redirect_url = processing_url
    else:
        redirect_url = pay_data.get("body", {}).get("returnUrl")

    return {
        "status": "OK",
        "gateway_token": token,
        "result": "pending",
        "processing_url": redirect_url,
        "redirect_request": response_redirect_params(redirect_url),
        "logs": response_logs_params(pay_data)
    }


def gateway_payout_response(payout_data: dict) -> Dict:
    processing_url = payout_data.get("processing_url")
    token = payout_data.get("body", {}).get("merOrdId")

    return {
        "status": "OK",
        "gateway_token": token,
        "result": "pending",
        "processing_url": processing_url,
        "redirect_request": response_redirect_params(processing_url),
        "logs": response_logs_params(payout_data)
    }


def gateway_status_response(status_data: dict) -> Dict:
    gateway_response = status_data.get("response", {}).get("response", {})
    gateway_status = gateway_response.get("tradeStatus")
    if gateway_status:
        details = f'Transaction {gateway_status}'
    else:
        details = f'Transaction error'

    mer_ord_amt = gateway_response.get("merOrdAmt")
    gateway_amount = int(Decimal(mer_ord_amt) * 100) if mer_ord_amt is not None else None
    operation_type = status_data.get("operation_type")

    response = {
        "result": "OK",
        "status": status_mapping(operation_type, gateway_status),
        "details": details,
        "amount": gateway_amount,
        "currency": status_data.get("currency"),
        "logs": response_logs_params(status_data)
    }

    return response


def gateway_decline_response(decline_data: dict) -> Dict:
    status = "declined"
    details = f'Transaction {status}'
    amount = decline_data.get("body", {}).get("merOrdAmt")

    result = {
        "result": "OK",
        "status": status,
        "details": details,
        "amount":amount,
        "logs": response_logs_params(decline_data)
    }
    return result


def customer_params(data: dict) -> str:
    params = {
        "name": data.get("first_name", ""),
        "email": data.get("email", ""),
        "mobile": data.get("phone", "")
    }

    return "&".join(f"{k}={v}" for k, v in params.items() if v)


def payee_params(customer_data: dict, bank_account_data) -> str:
    bank_params = additional_bank_params(customer_data, bank_account_data)

    params = {
        "notifyUrl": f"{config.BASE_URL}/callback",
        "recvBankAcctName": bank_account_data.get("account_holder", ""),
        "recvBankAccNumber": bank_account_data.get("account_number", ""),
        "bankCode": bank_account_data.get("bank_name", ""),
        "recvBankProvince": bank_account_data.get("bank_state", ""),
        "recvBankCity": bank_account_data.get("bank_city", ""),
        "recvBankBranch": bank_params,
        "corpPersonFlag": "1"
    }
    json_string = json.dumps([params], ensure_ascii=False, separators=(",", ":"))
    return base64.b64encode(json_string.encode("utf-8")).decode("utf-8")


def additional_bank_params(customer_data: dict, bank_account_data) -> str:
    params = {
        "ifsc": bank_account_data.get("ifsc_code", ""),
        "method": "IMPS",
        "name": customer_data.get("first_name", ""),
        "email": customer_data.get("email", ""),
        "mobile": customer_data.get("phone", "")
    }
    return "&".join(f"{k}={v}" for k, v in params.items() if v)

def response_redirect_params(url: str) -> Dict:
    return {
        "url": url,
        "type": "get"
    }


def response_logs_params(data: dict) -> list:
    gateway_response = data.get("response", {})

    return [
        {
            "gateway": "ZhiXinFu",
            "request": {
                "url": data.get("url"),
                "params": data.get("body")
            },
            "status": gateway_response.get("status_code"),
            "response": gateway_response.get("response"),
            "kind": data.get("kind"),
            "created_at": datetime.now().isoformat(),
            "duration": gateway_response.get("duration"),
        }
    ]


def status_mapping(operation_type: str, status: str) -> str:
    if operation_type == "pay":
        mapping = {
            "approved": ["completed"],
            "declined": ["closed"]
        }
    else:
        mapping = {
            "approved": ["success"],
            "declined": ["failure"]
        }

    for key, values in mapping.items():
        if status in values:
            return key

    return "pending"


def parse_redirect_url(text: str) -> str | None:
    try:
        m = re.search(r"window\.location\.href\s*=\s*'([^']+)'", text)
        return m.group(1)
    except (TypeError, AttributeError):
        return None

