import jwt
import base64
import hashlib
from fastapi import Response
from fastapi.encoders import jsonable_encoder
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.PublicKey import RSA
from Crypto.Signature import pkcs1_15
from Crypto.Hash import SHA1


import config
from client.http import send_request
from utils.db import DatabaseStorage
from schemas.payment import PaymentRequest
from schemas.callback import GatewayCallback
from schemas.status import GatewayStatus
from utils.logger import logger
from gateway.builder import (
    gateway_pay_body,
    gateway_payout_body,
    gateway_status_body,
    gateway_pay_response,
    gateway_status_response,
    gateway_callback_body,
    gateway_decline_response,
    gateway_payout_response
)


db = DatabaseStorage()


async def handle_pay(data: PaymentRequest):
    url = gateway_url("payin")
    raw_data = data.model_dump(exclude_none=True)
    logger.info(f"Business pay request body: {raw_data}")

    bearer_token = raw_data.get("payment").get("merchant_private_key")
    payment_token = raw_data.get("payment").get("token")
    merchant_key = raw_data.get("settings").get("merchant_key")

    headers = headers_param()
    pay_body = gateway_pay_body(raw_data)
    signature = gateway_signature_md5( pay_body, merchant_key)
    pay_body["signMsg"] = signature

    response = send_request(url, headers, jsonable_encoder(pay_body))
    database_insert(payment_token, bearer_token, merchant_key)
    pay_data = {
        "kind": "pay",
        "url": url,
        "body": pay_body,
        "response": response
    }

    return response_handler(pay_data)


async def handle_payout(data: PaymentRequest):
    url = gateway_url("payout")
    raw_data = data.model_dump(exclude_none=True)
    logger.info(f"Business payout request body: {raw_data}")

    bearer_token = raw_data.get("payment").get("merchant_private_key")
    payment_token = raw_data.get("payment").get("token")
    private_key = raw_data.get("settings").get("private_key")
    public_key = raw_data.get("settings").get("public_key")
    processing_url = raw_data.get("processing_url")

    headers = headers_param()
    payout_body = gateway_payout_body(raw_data)
    signature = gateway_signature_rsa(payout_body, private_key)
    payout_body["signMsg"] = signature

    response = send_request(url, headers, jsonable_encoder(payout_body))
    database_insert(payment_token, bearer_token, public_key)
    payout_data = {
        "kind": "payout",
        "url": url,
        "body": payout_body,
        "response": response,
        "processing_url": processing_url
    }
    return response_handler(payout_data)


async def handle_status(data: GatewayStatus):
    raw_data = data.model_dump(exclude_none=True)
    request_body = raw_data.get("payment", {})
    logger.info(f"Business status request body: {raw_data}")

    operation_type = request_body.get("operation_type")
    status_body = gateway_status_body(operation_type, raw_data)

    if operation_type == "pay":
        url = gateway_url("payin_status")
        merchant_key = raw_data.get("settings").get("merchant_key")
        signature = gateway_signature_md5(status_body, merchant_key)
    else:
        url = gateway_url("payout_status")
        merchant_key = raw_data.get("settings").get("private_key")
        signature = gateway_signature_rsa(status_body, merchant_key)

    headers = headers_param()
    status_body = gateway_status_body(operation_type, raw_data)
    status_body["signMsg"] = signature

    response = send_request(url, headers, status_body)
    status_data = {
        "kind": "status",
        "url": url,
        "operation_type": operation_type,
        "body": status_body,
        "response": response,
        "currency": request_body.get("gateway_currency")
    }

    return response_handler(status_data)


async def handle_callback(data: GatewayCallback):
    raw_data = data.model_dump(exclude_none=True)
    print(raw_data)
    logger.info(f"Gateway callback body: {raw_data}")
    bearer_token, api_key = db.get_token(raw_data.get("merOrdId"))
    sign_type = raw_data.get("signType")
    if sign_type == "MD5":
        signature = gateway_signature_md5(raw_data, api_key)
        print(signature)
        verified = signature == raw_data.get("signMsg")
    else:
        verified = gateway_signature_rsa(raw_data, api_key, sign_verify=True)

    if bearer_token and verified:
        gateway_token, callback_body = gateway_callback_body(raw_data)

        secure_data = merchant_token_encrypt(bearer_token, config.SIGN_KEY)
        jwt_payload = {
            **callback_body,
            "secure": secure_data
        }
        jwt_token = callback_jwt(jwt_payload, config.SIGN_KEY)
        callback_headers = {
            "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/json"
        }

        url = f"{config.BUSINESS_URL}/callbacks/v2/gateway_callbacks/{gateway_token}"
        send_request(url, callback_headers, callback_body)
        return Response(content="notifysuccess", status_code=200)
    else:
        return Response(content="Transaction not found", status_code=404)


def callback_jwt(callback_body: dict, sign_key: str) -> str:
    return jwt.encode(
        payload=callback_body,
        key=sign_key,
        algorithm="HS512"
    )


def merchant_token_encrypt(merchant_token: str, sign_key: str) -> dict:
    def pad(data: bytes) -> bytes:
        pad_len = 16 - (len(data) % 16)
        return data + bytes([pad_len] * pad_len)

    key = sign_key.encode('utf-8')[:32]
    iv = get_random_bytes(16)

    cipher = AES.new(key, AES.MODE_CBC, iv)
    padded_data = pad(merchant_token.encode('utf-8'))
    encrypted = cipher.encrypt(padded_data)

    return {
        "encrypted_data": base64.b64encode(encrypted).decode('utf-8'),
        "iv_value": base64.b64encode(iv).decode('utf-8')
    }


def gateway_signature_md5(data: dict, api_key: str) -> str | bool:
        data.pop("signMsg", None)
        items = [(k, v) for k, v in data.items() if v not in (None, "")]
        items.sort(key=lambda x: x[0])
        try:
            base_str = "&".join(f"{k}={v}" for k, v in items) + api_key
            return hashlib.md5(base_str.encode("utf-8")).hexdigest()
        except TypeError:
            return False



def gateway_signature_rsa(data: dict, api_key: str, sign_verify=False) -> str | bool:
        data.pop("signMsg", None)
        params = [(k, str(v)) for k, v in data.items() if v not in (None, "")]
        params.sort(key=lambda x: x[0])
        base_str = "&".join(f"{k}={v}" for k, v in params)

        key = RSA.import_key(api_key)
        sha_hash = SHA1.new(base_str.encode("utf-8"))

        if sign_verify:
            try:
                signature = base64.b64decode(data["signMsg"])
                pkcs1_15.new(key).verify(sha_hash, signature)
                return True
            except (ValueError, TypeError):
                return False
        else:
            sign_bytes = pkcs1_15.new(key).sign(sha_hash)
            return base64.b64encode(sign_bytes).decode("ascii")


def headers_param() -> dict:
    return {
        "Content-Type": "application/x-www-form-urlencoded"
    }


def gateway_url(kind: str) -> str:
    mapping = {
        "payin": ("inr", "deposit"),
        "payin_status": ("query", "deposit"),
        "payout": ("payout", "single"),
        "payout_status": ("query", "payout"),
    }

    sub, path = mapping[kind]
    return f"https://{sub}.{config.GATEWAY_URL}/{path}/"

def response_handler(data):
    request_type = data.get("kind")
    response = data.get("response")

    if response.get("status") == "ok":
        if request_type == "pay":
            return gateway_pay_response(data)
        elif request_type == "payout":
            return gateway_payout_response(data)
        elif request_type == "status":
            return gateway_status_response(data)
        return None
    else:
        return gateway_decline_response(data)


def database_insert(token, bearer_token, api_key=None):
    if token:
        db.insert_token(token, bearer_token, api_key)
        db.delete_old_tokens()

