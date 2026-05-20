"""
Input validation helpers for CLI arguments and order parameters.
All validation raises ValueError with a human-readable message on failure.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

from .logging_config import get_logger

logger = get_logger(__name__)

# ── Allowed values ─────────────────────────────────────────────────────────────
VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}  # extensible
VALID_TIME_IN_FORCE = {"GTC", "IOC", "FOK"}

# Rough sanity bounds (not exchange-enforced, just safety rails)
MAX_QUANTITY = Decimal("1_000_000")
MIN_QUANTITY = Decimal("0.000001")
MAX_PRICE = Decimal("10_000_000")
MIN_PRICE = Decimal("0.000001")


# ── Helpers ────────────────────────────────────────────────────────────────────

def _to_decimal(value: str | float | Decimal, field: str) -> Decimal:
    """Convert *value* to Decimal or raise ValueError."""
    try:
        return Decimal(str(value))
    except InvalidOperation:
        raise ValueError(f"'{field}' must be a valid number; got: {value!r}")


# ── Public validators ──────────────────────────────────────────────────────────

def validate_symbol(symbol: str) -> str:
    """
    Normalise and validate a trading symbol.

    Rules:
    - Non-empty string
    - Uppercase letters/digits only
    - Length between 3 and 20 characters
    """
    if not symbol or not isinstance(symbol, str):
        raise ValueError("'symbol' must be a non-empty string.")

    symbol = symbol.upper().strip()

    if not symbol.isalnum():
        raise ValueError(
            f"'symbol' must contain only letters and digits; got: {symbol!r}"
        )
    if not (3 <= len(symbol) <= 20):
        raise ValueError(
            f"'symbol' length must be 3–20 characters; got: {symbol!r} ({len(symbol)} chars)"
        )

    logger.debug("Symbol validated: %s", symbol)
    return symbol


def validate_side(side: str) -> str:
    """Validate order side (BUY / SELL)."""
    side = side.upper().strip()
    if side not in VALID_SIDES:
        raise ValueError(
            f"'side' must be one of {sorted(VALID_SIDES)}; got: {side!r}"
        )
    logger.debug("Side validated: %s", side)
    return side


def validate_order_type(order_type: str) -> str:
    """Validate order type (MARKET / LIMIT / STOP_MARKET)."""
    order_type = order_type.upper().strip()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"'order_type' must be one of {sorted(VALID_ORDER_TYPES)}; got: {order_type!r}"
        )
    logger.debug("Order type validated: %s", order_type)
    return order_type


def validate_quantity(quantity: str | float | Decimal) -> Decimal:
    """Validate and return quantity as Decimal."""
    qty = _to_decimal(quantity, "quantity")
    if qty <= 0:
        raise ValueError(f"'quantity' must be > 0; got: {qty}")
    if qty < MIN_QUANTITY:
        raise ValueError(f"'quantity' is below minimum ({MIN_QUANTITY}); got: {qty}")
    if qty > MAX_QUANTITY:
        raise ValueError(f"'quantity' exceeds maximum ({MAX_QUANTITY}); got: {qty}")
    logger.debug("Quantity validated: %s", qty)
    return qty


def validate_price(price: str | float | Decimal | None, order_type: str) -> Optional[Decimal]:
    """
    Validate price field.

    - Required for LIMIT orders.
    - Must be None / omitted for MARKET orders.
    - Required for STOP_MARKET as the stop price.
    """
    order_type = order_type.upper()

    if order_type in ("MARKET", "STOP_MARKET"):
        if price is not None:
            logger.warning(
                "Price supplied for %s order — it will be ignored.", order_type
            )
        return None

    # LIMIT — price is required
    if price is None:
        raise ValueError(
            f"'price' is required for {order_type} orders."
        )

    p = _to_decimal(price, "price")
    if p <= 0:
        raise ValueError(f"'price' must be > 0; got: {p}")
    if p < MIN_PRICE:
        raise ValueError(f"'price' is below minimum ({MIN_PRICE}); got: {p}")
    if p > MAX_PRICE:
        raise ValueError(f"'price' exceeds maximum ({MAX_PRICE}); got: {p}")

    logger.debug("Price validated: %s", p)
    return p


def validate_stop_price(
    stop_price: str | float | Decimal | None,
    order_type: str,
) -> Optional[Decimal]:
    """
    Validate stop_price for STOP_MARKET orders.
    Required when order_type == STOP_MARKET.
    """
    order_type = order_type.upper()
    if order_type != "STOP_MARKET":
        return None

    if stop_price is None:
        raise ValueError("'stop_price' is required for STOP_MARKET orders.")

    sp = _to_decimal(stop_price, "stop_price")
    if sp <= 0:
        raise ValueError(f"'stop_price' must be > 0; got: {sp}")

    logger.debug("Stop price validated: %s", sp)
    return sp


def validate_time_in_force(tif: Optional[str], order_type: str) -> Optional[str]:
    """
    Validate timeInForce.
    Defaults to GTC for LIMIT orders if not provided.
    Ignored for MARKET orders.
    """
    order_type = order_type.upper()

    if order_type == "MARKET":
        return None  # not applicable

    if tif is None:
        return "GTC"  # sensible default

    tif = tif.upper().strip()
    if tif not in VALID_TIME_IN_FORCE:
        raise ValueError(
            f"'time_in_force' must be one of {sorted(VALID_TIME_IN_FORCE)}; got: {tif!r}"
        )
    return tif


# ── Aggregate validator ────────────────────────────────────────────────────────

def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float | Decimal,
    price: str | float | Decimal | None = None,
    stop_price: str | float | Decimal | None = None,
    time_in_force: Optional[str] = None,
) -> dict:
    """
    Run all validators in one call and return a cleaned params dict.

    Raises:
        ValueError: if any parameter is invalid.
    """
    logger.info("Validating order parameters…")

    cleaned = {
        "symbol": validate_symbol(symbol),
        "side": validate_side(side),
        "order_type": validate_order_type(order_type),
        "quantity": validate_quantity(quantity),
        "price": validate_price(price, order_type),
        "stop_price": validate_stop_price(stop_price, order_type),
        "time_in_force": validate_time_in_force(time_in_force, order_type),
    }

    logger.info("All order parameters passed validation.")
    return cleaned
