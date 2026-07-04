"""Thin wrapper around the Binance USDT-M Futures REST API.

Implemented with plain `requests` calls (no python-binance dependency) so the
signing / request logic is fully visible and easy to audit. Defaults to the
Futures Testnet base URL.
"""
import hashlib
import hmac
import logging
import time
from urllib.parse import urlencode

import requests

from .exceptions import BinanceAPIError, NetworkError

logger = logging.getLogger("trading_bot.client")


class BinanceFuturesClient:
    """Minimal client for placing orders on Binance USDT-M Futures (testnet)."""

    def __init__(
        self,
        api_key: str = None,
        api_secret: str = None,
        base_url: str = "https://testnet.binancefuture.com",
        recv_window: int = 5000,
        timeout: int = 10,
        dry_run: bool = False,
    ):
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip("/")
        self.recv_window = recv_window
        self.timeout = timeout
        self.dry_run = dry_run

        self.session = requests.Session()
        if api_key:
            self.session.headers.update({"X-MBX-APIKEY": api_key})

    # ------------------------------------------------------------------ #
    # Low-level request handling
    # ------------------------------------------------------------------ #
    def _sign(self, params: dict) -> dict:
        if not self.api_secret:
            raise BinanceAPIError("Cannot sign request: no API secret configured.")
        query = urlencode(params)
        signature = hmac.new(
            self.api_secret.encode("utf-8"), query.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        params["signature"] = signature
        return params

    def _request(self, method: str, path: str, params: dict = None, signed: bool = False):
        params = dict(params or {})
        url = f"{self.base_url}{path}"

        if signed:
            params["timestamp"] = int(time.time() * 1000)
            params["recvWindow"] = self.recv_window
            if not self.dry_run:
                params = self._sign(params)

        logger.info("REQUEST %s %s params=%s", method, path, _redact(params))

        if self.dry_run:
            fake = _simulate_response(method, path, params)
            logger.info("DRY-RUN RESPONSE %s %s -> %s", method, path, fake)
            return fake

        try:
            response = self.session.request(method, url, params=params, timeout=self.timeout)
        except requests.exceptions.RequestException as exc:
            logger.error("NETWORK ERROR %s %s -> %s", method, path, exc)
            raise NetworkError(f"Network error calling {path}: {exc}") from exc

        try:
            data = response.json()
        except ValueError:
            data = {"raw": response.text}

        if response.status_code >= 400:
            logger.error(
                "API ERROR %s %s status=%s body=%s", method, path, response.status_code, data
            )
            raise BinanceAPIError(
                f"Binance API error {response.status_code} on {path}: {data}"
            )

        logger.info("RESPONSE %s %s -> %s", method, path, data)
        return data

    # ------------------------------------------------------------------ #
    # Public endpoints
    # ------------------------------------------------------------------ #
    def ping(self):
        return self._request("GET", "/fapi/v1/ping")

    def server_time(self):
        return self._request("GET", "/fapi/v1/time")

    def get_symbol_price(self, symbol: str):
        return self._request("GET", "/fapi/v1/ticker/price", {"symbol": symbol})

    # ------------------------------------------------------------------ #
    # Trading endpoints
    # ------------------------------------------------------------------ #
    def new_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: float = None,
        time_in_force: str = "GTC",
        **extra,
    ):
        """Place a new order. `price`/`time_in_force` are only used for LIMIT orders."""
        params = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }
        if order_type == "LIMIT":
            if price is None:
                raise BinanceAPIError("LIMIT orders require a price.")
            params["price"] = price
            params["timeInForce"] = time_in_force
        params.update(extra)
        return self._request("POST", "/fapi/v1/order", params, signed=True)


def _redact(params: dict) -> dict:
    """Never write the signature to log files."""
    redacted = dict(params)
    if "signature" in redacted:
        redacted["signature"] = "***"
    return redacted


def _simulate_response(method: str, path: str, params: dict) -> dict:
    """Local simulated response used in --dry-run mode.

    Lets the CLI, validation, and logging be exercised end-to-end without a
    network connection or real API credentials.
    """
    if path == "/fapi/v1/order" and method == "POST":
        order_type = params.get("type")
        price = params.get("price")
        is_market = order_type == "MARKET"
        return {
            "orderId": 1_000_000 + int(time.time()) % 100_000,
            "symbol": params.get("symbol"),
            "status": "FILLED" if is_market else "NEW",
            "clientOrderId": f"dryrun_{int(time.time() * 1000)}",
            "side": params.get("side"),
            "type": order_type,
            "origQty": str(params.get("quantity")),
            "executedQty": str(params.get("quantity")) if is_market else "0",
            "avgPrice": (str(price) if not is_market else "63500.10") if price else "63500.10",
            "price": str(price) if price else "0",
            "updateTime": int(time.time() * 1000),
        }
    if path == "/fapi/v1/ping":
        return {}
    if path == "/fapi/v1/time":
        return {"serverTime": int(time.time() * 1000)}
    return {"simulated": True}
