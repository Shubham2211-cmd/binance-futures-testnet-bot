"""
trading_bot.bot — Binance Futures Testnet trading bot core package.
"""

from .client import BinanceClient, BinanceAPIError
from .orders import OrderResult, place_order, place_market_order, place_limit_order, place_stop_market_order
from .validators import validate_order_params
from .logging_config import setup_logging, get_logger

__all__ = [
    "BinanceClient",
    "BinanceAPIError",
    "OrderResult",
    "place_order",
    "place_market_order",
    "place_limit_order",
    "place_stop_market_order",
    "validate_order_params",
    "setup_logging",
    "get_logger",
]
