import time
import requests
import json
from requests.exceptions import HTTPError, RequestException
from utils.logger import logger


def send_request(url: str, headers: dict, payload: dict | str) -> dict:
    start_time = time.perf_counter()

    logger.info(f"Gateway request URL: {url}")
    logger.info(f"Gateway request params: {payload}")

    try:
        response = requests.post(url=url, headers=headers, data=payload, timeout=30)
        logger.info(f"Gateway response: {response.text}")
        response.raise_for_status()

        try:
            parsed = response.json()
        except json.JSONDecodeError:
            parsed = response.text

        result = {
            "status": "ok",
            "status_code": response.status_code,
            "response": parsed
        }
    except (HTTPError, RequestException) as http_err:
        result = {
            "status": "error",
            "error": str(http_err),
            "status_code": getattr(http_err.response, "status_code", None)
        }
        resp = getattr(http_err, "response", None)
        if resp is not None and hasattr(resp, "text"):
            result["response"] = resp.text

    result["duration"] = round(time.perf_counter() - start_time, 4)
    return result

