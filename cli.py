#!/usr/bin/env python3
"""CLI entry point for the simplified Binance Futures Testnet trading bot.

Examples:
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 --dry-run
    python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 65000 --dry-run
"""
import argparse
import os
import sys

from bot.client import BinanceFuturesClient
from bot.exceptions import TradingBotError, ValidationError
from bot.logging_config import setup_logging
from bot.orders import OrderManager
from bot.validators import validate_order_params

DEFAULT_BASE_URL = "https://testnet.binancefuture.com"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Place MARKET or LIMIT orders on Binance Futures Testnet (USDT-M).",
    )
    parser.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
    parser.add_argument(
        "--side", required=True, choices=["BUY", "SELL", "buy", "sell"], help="Order side"
    )
    parser.add_argument(
        "--type",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT", "market", "limit"],
        help="Order type",
    )
    parser.add_argument("--quantity", required=True, help="Order quantity")
    parser.add_argument("--price", default=None, help="Limit price (required for LIMIT orders)")

    parser.add_argument(
        "--api-key",
        default=os.getenv("BINANCE_API_KEY"),
        help="Binance testnet API key (or set BINANCE_API_KEY env var)",
    )
    parser.add_argument(
        "--api-secret",
        default=os.getenv("BINANCE_API_SECRET"),
        help="Binance testnet API secret (or set BINANCE_API_SECRET env var)",
    )
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="API base URL")
    parser.add_argument("--log-file", default="logs/trading_bot.log", help="Path to log file")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate the order locally without any network call (no API keys needed)",
    )
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    logger = setup_logging(args.log_file)

    try:
        params = validate_order_params(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
        )
    except ValidationError as exc:
        logger.error("Validation failed: %s", exc)
        print(f"Input error: {exc}")
        return 2

    if not args.dry_run and (not args.api_key or not args.api_secret):
        msg = (
            "No API key/secret provided. Pass --api-key/--api-secret, set the "
            "BINANCE_API_KEY / BINANCE_API_SECRET environment variables, or use "
            "--dry-run to simulate an order without credentials."
        )
        logger.error(msg)
        print(f"Configuration error: {msg}")
        return 2

    client = BinanceFuturesClient(
        api_key=args.api_key,
        api_secret=args.api_secret,
        base_url=args.base_url,
        dry_run=args.dry_run,
    )
    manager = OrderManager(client)

    try:
        manager.place_order(
            symbol=params["symbol"],
            side=params["side"],
            order_type=params["order_type"],
            quantity=params["quantity"],
            price=params["price"],
        )
    except TradingBotError as exc:
        logger.error("Order placement failed: %s", exc)
        return 1
    except Exception as exc:  # noqa: BLE001 - final safety net, always logged
        logger.exception("Unexpected error: %s", exc)
        print(f"Unexpected error: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
