"""Stripe API client \u2014 intentionally has no retry, timeout, or error handling."""

import os
import random
import time
import uuid

import requests


def create_payment_intent(amount: int, currency: str, payment_method: str) -> dict:
    try:
        base_url = os.environ.get("STRIPE_BASE_URL", "https://api.stripe.com")
        api_key = os.environ["STRIPE_API_KEY"]
        idempotency_key = str(uuid.uuid4())
        attempts = 0
        while True:
            response = requests.post(
                f"{base_url}/v1/payment_intents",
                auth=(api_key, ""),
                data={
                    "amount": amount,
                    "currency": currency,
                    "payment_method": payment_method,
                    "confirm": True,
                },
                headers={"Idempotency-Key": idempotency_key},
                timeout=10,
            )
            if response.status_code >= 400:
                if response.status_code in (429, 502, 503) and attempts < 2:
                    delay = 2 ** attempts
                    if response.status_code == 429:
                        retry_after = response.headers.get("Retry-After")
                        if retry_after is not None:
                            try:
                                delay = min(int(retry_after), 10)
                            except ValueError:
                                pass
                    time.sleep(delay + random.uniform(0, 0.5))
                    attempts += 1
                    continue
                return {"error": "vendor_error", "status_code": response.status_code}
            if response.text:
                try:
                    parsed = response.json()
                except ValueError:
                    return {"error": "malformed_response", "message": "Invalid JSON from Stripe"}
                if not isinstance(parsed, dict) or not parsed:
                    return {"error": "empty_response", "message": "Empty or invalid response body"}
                return parsed
            return {"status_code": response.status_code}
    except KeyError:
        return {"error": "config_error", "message": "Missing STRIPE_API_KEY"}
    except requests.exceptions.Timeout:
        return {"error": "timeout", "message": "Stripe request timed out"}
    except requests.exceptions.ConnectionError:
        return {"error": "connection_error", "message": "Could not connect to Stripe"}
    except requests.exceptions.RequestException:
        return {"error": "request_error", "message": "Stripe request failed"}
