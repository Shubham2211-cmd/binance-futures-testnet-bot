"""
Binance Futures Testnet REST API client.

Handles:
- HMAC-SHA256 request signing
- Timestamp synchronisation
- HTTP session management with retries
- Structured error handling and logging
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .logging_config import get_logger

logger = get_logger(__name__)

# ── Constants ──────────────────────────────────────────────────────────────────
TESTNET_BASE_URL = "https://testnet.binancefuture.com"
DEFAULT_TIMEOUT = 10  # seconds
MAX_RETRIES = 3
RETRY_BACKOFF = 0.5  # seconds


class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error response."""

    def __init__(self, code: int, message: str, http_status: int = 0) -> None:
        self.code = code
        self.message = message
        self.http_status = http_status
        super().__init__(f"Binance API error {code}: {message} (HTTP {http_status})")


class BinanceClient:
    """
    Lightweight wrapper around the Binance Futures Testnet REST API.

    Args:
        api_key:    Your Binance Futures Testnet API key.
        api_secret: Your Binance Futures Testnet API secret.
        base_url:   Override the default testnet base URL.
        timeout:    HTTP request timeout in seconds.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("Both 'api_key' and 'api_secret' must be non-empty strings.")

        self.api_key = api_key
        self._api_secret = api_secret.encode()  # bytes for hmac
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        self._session = self._build_session()
        logger.info("BinanceClient initialised — base_url=%s", self.base_url)

    # ── Session setup ──────────────────────────────────────────────────────────

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        retry_strategy = Retry(
            total=MAX_RETRIES,
            backoff_factor=RETRY_BACKOFF,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST", "DELETE"],
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        session.headers.update({"X-MBX-APIKEY": self.api_key})
        return session

    # ── Signing ────────────────────────────────────────────────────────────────

    def _sign(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Add current timestamp and HMAC-SHA256 signature to *params*."""
        params["timestamp"] = int(time.time() * 1000)
        query_string = urlencode(params)
        signature = hmac.new(
            self._api_secret,
            query_string.encode(),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    # ── HTTP helpers ───────────────────────────────────────────────────────────

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Dict[str, Any]:
        """
        Execute an HTTP request against the Binance API.

        Args:
            method: HTTP verb ('GET', 'POST', 'DELETE').
            path:   API endpoint path (e.g. '/fapi/v1/order').
            params: Query / body parameters.
            signed: Whether to HMAC-sign the request.

        Returns:
            Parsed JSON response as a dict.

        Raises:
            BinanceAPIError: For Binance-level errors (non-2xx or error JSON).
            requests.RequestException: For network / transport failures.
        """
        params = params or {}
        if signed:
            params = self._sign(params)

        url = f"{self.base_url}{path}"
        logger.debug(
            "→ %s %s | params=%s",
            method,
            url,
            {k: v for k, v in params.items() if k != "signature"},
        )

        try:
            if method == "GET":
                response = self._session.get(url, params=params, timeout=self.timeout)
            elif method == "POST":
                response = self._session.post(url, params=params, timeout=self.timeout)
            elif method == "DELETE":
                response = self._session.delete(url, params=params, timeout=self.timeout)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network connection error: %s", exc)
            raise
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out after %ss: %s", self.timeout, exc)
            raise
        except requests.exceptions.RequestException as exc:
            logger.error("Unexpected request error: %s", exc)
            raise

        logger.debug("← HTTP %s | body=%s", response.status_code, response.text[:500])

        # Parse JSON
        try:
            data = response.json()
        except ValueError:
            logger.error("Non-JSON response (HTTP %s): %s", response.status_code, response.text)
            response.raise_for_status()
            return {}

        # Binance error format: {"code": <negative int>, "msg": "..."}
        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            raise BinanceAPIError(
                code=data.get("code", -1),
                message=data.get("msg", "Unknown error"),
                http_status=response.status_code,
            )

        if not response.ok:
            raise BinanceAPIError(
                code=response.status_code,
                message=response.text,
                http_status=response.status_code,
            )

        return data

    # ── Public API methods ─────────────────────────────────────────────────────

    def get_server_time(self) -> int:
        """Return Binance server time in milliseconds."""
        data = self._request("GET", "/fapi/v1/time")
        return data["serverTime"]

    def ping(self) -> bool:
        """Return True if the testnet is reachable."""
        try:
            self._request("GET", "/fapi/v1/ping")
            logger.info("Testnet ping: OK")
            return True
        except Exception as exc:
            logger.warning("Testnet ping failed: %s", exc)
            return False

    def get_exchange_info(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        """Fetch exchange info (optionally filtered by symbol)."""
        params = {}
        if symbol:
            params["symbol"] = symbol.upper()
        return self._request("GET", "/fapi/v1/exchangeInfo", params=params)

    def get_account_info(self) -> Dict[str, Any]:
        """Fetch account balance and position information (signed)."""
        return self._request("GET", "/fapi/v2/account", signed=True)

    def place_order(self, **kwargs) -> Dict[str, Any]:
        """
        Place a futures order.

        Keyword Args:
            symbol (str):           Trading pair, e.g. 'BTCUSDT'.
            side (str):             'BUY' or 'SELL'.
            type (str):             'MARKET', 'LIMIT', 'STOP_MARKET', etc.
            quantity (str):         Order quantity.
            price (str, optional):  Required for LIMIT orders.
            stopPrice (str, opt):   Required for STOP_MARKET orders.
            timeInForce (str, opt): 'GTC', 'IOC', 'FOK' (LIMIT only).
            reduceOnly (bool, opt): Reduce-only flag.

        Returns:
            Order response dict from Binance.
        """
        logger.info(
            "Placing %s %s order — symbol=%s qty=%s price=%s",
            kwargs.get("side"),
            kwargs.get("type"),
            kwargs.get("symbol"),
            kwargs.get("quantity"),
            kwargs.get("price", "N/A"),
        )
        response = self._request("POST", "/fapi/v1/order", params=kwargs, signed=True)
        logger.info("Order placed successfully — orderId=%s status=%s", response.get("orderId"), response.get("status"))
        return response

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order by orderId."""
        params = {"symbol": symbol.upper(), "orderId": order_id}
        logger.info("Cancelling order %s for %s", order_id, symbol)
        return self._request("DELETE", "/fapi/v1/order", params=params, signed=True)

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """Return all open orders (optionally for a specific symbol)."""
        params = {}
        if symbol:
            params["symbol"] = symbol.upper()
        return self._request("GET", "/fapi/v1/openOrders", params=params, signed=True)

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Fetch details for a specific order."""
        params = {"symbol": symbol.upper(), "orderId": order_id}
        return self._request("GET", "/fapi/v1/order", params=params, signed=True)

    def close(self) -> None:
        """Close the underlying HTTP session."""
        self._session.close()
        logger.debug("HTTP session closed.")

    # ── Context manager support ────────────────────────────────────────────────

    def __enter__(self) -> "BinanceClient":
        return self

    def __exit__(self, *args) -> None:
        self.close()
