"""Custom exception hierarchy for the trading bot."""


class TradingBotError(Exception):
    """Base class for all trading bot errors."""


class ValidationError(TradingBotError):
    """Raised when user-supplied input fails validation."""


class BinanceAPIError(TradingBotError):
    """Raised when Binance returns an error response (HTTP 4xx/5xx)."""


class NetworkError(TradingBotError):
    """Raised when a network-level failure occurs while calling the API."""
