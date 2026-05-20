"""
Order placement logic — sits between the CLI and the raw API client.

Responsibilities:
- Convert validated Python params into Binance API payload format
- Call BinanceClient.place_order()
- Return a normalised OrderResult for clean display
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, Optional

from .client import BinanceClient, BinanceAPIError
from .logging_config import get_logger

logger = get_logger(__name__)


# ── Result dataclass ───────────────────────────────────────────────────────────

@dataclass
class OrderResult:
    """Normalised representation of a Binance order response."""

    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    status: Optional[str] = None
    orig_qty: Optional[str] = None
    executed_qty: Optional[str] = None
    avg_price: Optional[str] = None
    price: Optional[str] = None
    stop_price: Optional[str] = None
    time_in_force: Optional[str] = None
    update_time: Optional[int] = None
    raw: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None
    error_code: Optional[int] = None

    @classmethod
    def from_api_response(cls, data: Dict[str, Any]) -> "OrderResult":
        """Build an OrderResult from a successful Binance API response."""
        return cls(
            success=True,
            order_id=data.get("orderId"),
            client_order_id=data.get("clientOrderId"),
            symbol=data.get("symbol"),
            side=data.get("side"),
            order_type=data.get("type"),
            status=data.get("status"),
            orig_qty=data.get("origQty"),
            executed_qty=data.get("executedQty"),
            avg_price=data.get("avgPrice"),
            price=data.get("price"),
            stop_price=data.get("stopPrice"),
            time_in_force=data.get("timeInForce"),
            update_time=data.get("updateTime"),
            raw=data,
        )

    @classmethod
    def from_error(cls, message: str, code: Optional[int] = None) -> "OrderResult":
        """Build an OrderResult representing a failure."""
        return cls(
            success=False,
            error_message=message,
            error_code=code,
        )

    def display(self) -> str:
        """Return a pretty-printed summary string."""
        if not self.success:
            lines = [
                "╔══════════════════════════════════════╗",
                "║         ORDER FAILED                 ║",
                "╚══════════════════════════════════════╝",
                f"  Error Code   : {self.error_code or 'N/A'}",
                f"  Message      : {self.error_message}",
            ]
            return "\n".join(lines)

        lines = [
            "╔══════════════════════════════════════╗",
            "║       ORDER PLACED SUCCESSFULLY      ║",
            "╚══════════════════════════════════════╝",
            f"  Order ID     : {self.order_id}",
            f"  Client OID   : {self.client_order_id}",
            f"  Symbol       : {self.symbol}",
            f"  Side         : {self.side}",
            f"  Type         : {self.order_type}",
            f"  Status       : {self.status}",
            f"  Orig Qty     : {self.orig_qty}",
            f"  Executed Qty : {self.executed_qty}",
        ]

        if self.avg_price and self.avg_price != "0":
            lines.append(f"  Avg Price    : {self.avg_price}")
        if self.price and self.price != "0":
            lines.append(f"  Limit Price  : {self.price}")
        if self.stop_price and self.stop_price != "0":
            lines.append(f"  Stop Price   : {self.stop_price}")
        if self.time_in_force:
            lines.append(f"  Time In Force: {self.time_in_force}")

        return "\n".join(lines)


# ── Order builder ──────────────────────────────────────────────────────────────

def _build_payload(
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
    time_in_force: Optional[str] = None,
) -> Dict[str, Any]:
    """Build the raw API payload dict from cleaned parameters."""
    payload: Dict[str, Any] = {
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "quantity": str(quantity),
    }

    if order_type == "LIMIT":
        payload["price"] = str(price)
        payload["timeInForce"] = time_in_force or "GTC"

    if order_type == "STOP_MARKET":
        payload["stopPrice"] = str(stop_price)

    return payload


# ── Public functions ───────────────────────────────────────────────────────────

def place_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
    time_in_force: Optional[str] = None,
) -> OrderResult:
    """
    Place an order via *client* and return an OrderResult.

    This function never raises; errors are captured in the returned OrderResult.

    Args:
        client:        Authenticated BinanceClient instance.
        symbol:        Trading pair (e.g. 'BTCUSDT').
        side:          'BUY' or 'SELL'.
        order_type:    'MARKET', 'LIMIT', or 'STOP_MARKET'.
        quantity:      Order quantity as Decimal.
        price:         Limit price (LIMIT orders only).
        stop_price:    Stop price (STOP_MARKET orders only).
        time_in_force: 'GTC', 'IOC', or 'FOK' (LIMIT orders only).

    Returns:
        OrderResult instance.
    """
    payload = _build_payload(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
        time_in_force=time_in_force,
    )

    logger.info(
        "Submitting order — %s %s %s @ %s (qty=%s)",
        side,
        order_type,
        symbol,
        price or stop_price or "MARKET",
        quantity,
    )
    logger.debug("API payload: %s", payload)

    try:
        response = client.place_order(**payload)
        result = OrderResult.from_api_response(response)
        logger.info(
            "Order accepted — id=%s status=%s executedQty=%s avgPrice=%s",
            result.order_id,
            result.status,
            result.executed_qty,
            result.avg_price,
        )
        return result

    except BinanceAPIError as exc:
        logger.error("Binance API error: code=%s msg=%s", exc.code, exc.message)
        return OrderResult.from_error(message=exc.message, code=exc.code)

    except Exception as exc:
        logger.exception("Unexpected error while placing order: %s", exc)
        return OrderResult.from_error(message=str(exc))


def place_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: Decimal,
) -> OrderResult:
    """Convenience wrapper for MARKET orders."""
    return place_order(
        client=client,
        symbol=symbol,
        side=side,
        order_type="MARKET",
        quantity=quantity,
    )


def place_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: Decimal,
    price: Decimal,
    time_in_force: str = "GTC",
) -> OrderResult:
    """Convenience wrapper for LIMIT orders."""
    return place_order(
        client=client,
        symbol=symbol,
        side=side,
        order_type="LIMIT",
        quantity=quantity,
        price=price,
        time_in_force=time_in_force,
    )


def place_stop_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: Decimal,
    stop_price: Decimal,
) -> OrderResult:
    """Convenience wrapper for STOP_MARKET orders."""
    return place_order(
        client=client,
        symbol=symbol,
        side=side,
        order_type="STOP_MARKET",
        quantity=quantity,
        stop_price=stop_price,
    )
