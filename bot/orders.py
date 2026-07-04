"""Order placement logic, decoupled from the CLI and from the raw HTTP client."""
import logging

from .client import BinanceFuturesClient
from .exceptions import BinanceAPIError, NetworkError

logger = logging.getLogger("trading_bot.orders")


class OrderManager:
    """Builds order requests, calls the client, and reports results."""

    def __init__(self, client: BinanceFuturesClient):
        self.client = client

    def place_order(self, symbol, side, order_type, quantity, price=None):
        summary = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
            "price": price if order_type == "LIMIT" else "N/A (market order)",
        }
        logger.info("Order request summary: %s", summary)
        print("\n=== Order Request ===")
        for key, value in summary.items():
            print(f"{key:>10}: {value}")

        try:
            response = self.client.new_order(
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
            )
        except (BinanceAPIError, NetworkError) as exc:
            logger.error("Order failed: %s", exc)
            print("\n=== Order FAILED ===")
            print(f"Error: {exc}")
            raise

        self._print_response(response)
        return response

    @staticmethod
    def _print_response(response: dict):
        print("\n=== Order Response ===")
        print(f"{'orderId':>12}: {response.get('orderId')}")
        print(f"{'status':>12}: {response.get('status')}")
        print(f"{'executedQty':>12}: {response.get('executedQty', 'N/A')}")
        print(f"{'avgPrice':>12}: {response.get('avgPrice', 'N/A')}")
        print(f"{'price':>12}: {response.get('price', 'N/A')}")
        print("\nOrder placed successfully.\n")
