#!/usr/bin/env python3
"""
cli.py — Command-line entry point for the Binance Futures Testnet Trading Bot.

Usage examples:
    # Market buy
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

    # Limit sell
    python cli.py --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3200

    # Stop-Market sell
    python cli.py --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 60000

    # Use .env file for credentials (recommended):
    #   BINANCE_API_KEY=<your key>
    #   BINANCE_API_SECRET=<your secret>

Environment variables (override CLI flags):
    BINANCE_API_KEY
    BINANCE_API_SECRET
    BINANCE_BASE_URL   (default: https://testnet.binancefuture.com)
    LOG_LEVEL          (default: INFO)
"""

from __future__ import annotations

import argparse
import os
import sys
from decimal import Decimal
from pathlib import Path

# ── Optional .env support ──────────────────────────────────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed; rely on real environment variables

# ── Bot imports ────────────────────────────────────────────────────────────────
from bot.logging_config import setup_logging, get_logger
from bot.client import BinanceClient, BinanceAPIError
from bot.validators import validate_order_params
from bot.orders import place_order

# ── Logger (configured after arg parsing so log level is known) ────────────────
logger = None  # set in main()


# ── Pretty print helpers ───────────────────────────────────────────────────────

def _divider(char: str = "─", width: int = 44) -> str:
    return char * width


def _print_request_summary(params: dict) -> None:
    print()
    print(_divider("═"))
    print("  ORDER REQUEST SUMMARY")
    print(_divider("─"))
    print(f"  Symbol       : {params['symbol']}")
    print(f"  Side         : {params['side']}")
    print(f"  Type         : {params['order_type']}")
    print(f"  Quantity     : {params['quantity']}")
    if params.get("price"):
        print(f"  Limit Price  : {params['price']}")
    if params.get("stop_price"):
        print(f"  Stop Price   : {params['stop_price']}")
    if params.get("time_in_force"):
        print(f"  Time In Force: {params['time_in_force']}")
    print(_divider("═"))


def _print_result(result) -> None:
    print()
    print(result.display())
    print()
    if result.success:
        print("✅  Order submitted successfully.")
    else:
        print("❌  Order failed. Check the log file for details.")
    print()


# ── Argument parser ────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet Trading Bot — place orders from the CLI.",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""
examples:
  python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
  python cli.py --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3200
  python cli.py --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 60000
        """,
    )

    # ── Credentials ──────────────────────────────────────────────────────────
    creds = parser.add_argument_group("credentials (can also be set via env vars)")
    creds.add_argument(
        "--api-key",
        default=os.getenv("BINANCE_API_KEY", ""),
        help="Binance Futures Testnet API key  [env: BINANCE_API_KEY]",
    )
    creds.add_argument(
        "--api-secret",
        default=os.getenv("BINANCE_API_SECRET", ""),
        help="Binance Futures Testnet API secret  [env: BINANCE_API_SECRET]",
    )
    creds.add_argument(
        "--base-url",
        default=os.getenv("BINANCE_BASE_URL", "https://testnet.binancefuture.com"),
        help="API base URL  [env: BINANCE_BASE_URL] (default: testnet)",
    )

    # ── Order parameters ──────────────────────────────────────────────────────
    order = parser.add_argument_group("order parameters")
    order.add_argument(
        "--symbol", required=True,
        help="Trading pair, e.g. BTCUSDT",
    )
    order.add_argument(
        "--side", required=True, choices=["BUY", "SELL"],
        type=str.upper,
        help="Order direction: BUY or SELL",
    )
    order.add_argument(
        "--type", dest="order_type", required=True,
        choices=["MARKET", "LIMIT", "STOP_MARKET"],
        type=str.upper,
        help="Order type: MARKET | LIMIT | STOP_MARKET",
    )
    order.add_argument(
        "--quantity", required=True,
        help="Order quantity (e.g. 0.001)",
    )
    order.add_argument(
        "--price",
        default=None,
        help="Limit price — required for LIMIT orders",
    )
    order.add_argument(
        "--stop-price",
        default=None,
        dest="stop_price",
        help="Stop price — required for STOP_MARKET orders",
    )
    order.add_argument(
        "--time-in-force",
        default=None,
        dest="time_in_force",
        choices=["GTC", "IOC", "FOK"],
        type=str.upper,
        help="Time-in-force for LIMIT orders (default: GTC)",
    )

    # ── Misc ──────────────────────────────────────────────────────────────────
    parser.add_argument(
        "--log-level",
        default=os.getenv("LOG_LEVEL", "INFO"),
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        type=str.upper,
        help="Logging verbosity (default: INFO)",
    )
    parser.add_argument(
        "--log-file",
        default=str(Path(__file__).parent / "logs" / "trading_bot.log"),
        help="Path to log file",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and print the request without submitting to the API",
    )
    parser.add_argument(
        "--ping",
        action="store_true",
        help="Ping the testnet and exit",
    )

    return parser


# ── Main ───────────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    # Configure logging first so every subsequent step is captured
    setup_logging(log_level=args.log_level, log_file=args.log_file)
    global logger
    logger = get_logger("cli")

    logger.info("Trading bot CLI started — dry_run=%s", args.dry_run)

    # ── Credential check ──────────────────────────────────────────────────────
    if not args.api_key or not args.api_secret:
        print(
            "\n❌  API credentials are missing.\n"
            "    Set BINANCE_API_KEY and BINANCE_API_SECRET as environment variables,\n"
            "    or pass --api-key / --api-secret flags.\n"
        )
        logger.error("Missing API credentials — aborting.")
        return 1

    # ── Validate inputs ───────────────────────────────────────────────────────
    try:
        cleaned = validate_order_params(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
            time_in_force=args.time_in_force,
        )
    except ValueError as exc:
        print(f"\n❌  Validation error: {exc}\n")
        logger.error("Validation failed: %s", exc)
        return 1

    _print_request_summary(cleaned)

    # ── Build client ──────────────────────────────────────────────────────────
    with BinanceClient(
        api_key=args.api_key,
        api_secret=args.api_secret,
        base_url=args.base_url,
    ) as client:

        # Ping-only mode
        if args.ping:
            ok = client.ping()
            print("\n✅  Testnet reachable." if ok else "\n❌  Testnet unreachable.")
            return 0 if ok else 1

        # Dry-run: skip actual submission
        if args.dry_run:
            print("⚠️   DRY RUN — no order was submitted to the API.")
            logger.info("Dry run — order not submitted.")
            return 0

        # ── Place the order ───────────────────────────────────────────────────
        result = place_order(
            client=client,
            symbol=cleaned["symbol"],
            side=cleaned["side"],
            order_type=cleaned["order_type"],
            quantity=cleaned["quantity"],
            price=cleaned.get("price"),
            stop_price=cleaned.get("stop_price"),
            time_in_force=cleaned.get("time_in_force"),
        )

        _print_result(result)
        logger.info(
            "CLI session complete — success=%s orderId=%s",
            result.success,
            result.order_id,
        )
        return 0 if result.success else 1


if __name__ == "__main__":
    sys.exit(main())
