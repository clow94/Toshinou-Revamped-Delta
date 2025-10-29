"""Minimal Bitget client wrapper used by the strategy."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Dict, Optional

import requests

logger = logging.getLogger(__name__)

BITGET_REST_ENDPOINT = "https://api.bitget.com"


@dataclass
class OrderResult:
    symbol: str
    side: str
    size: float
    price: float
    leverage: int
    client_order_id: Optional[str] = None


class BitgetClient:
    """Lightweight wrapper around Bitget REST endpoints.

    The class only implements the endpoints required by the GUI. It purposely
    avoids any opinionated logic so the trading strategy can be unit-tested by
    mocking this client.
    """

    def __init__(self, api_key: str, api_secret: str, passphrase: str) -> None:
        self.api_key = api_key
        self.api_secret = api_secret
        self.passphrase = passphrase

    # --- Public endpoints -------------------------------------------------
    def get_ticker_price(self, symbol: str) -> Optional[float]:
        """Return the latest mark price for ``symbol``.

        The method uses the public ticker endpoint so no API credentials are
        required. Network errors are logged and ``None`` is returned when the
        price cannot be retrieved.
        """

        try:
            response = requests.get(
                f"{BITGET_REST_ENDPOINT}/api/mix/v1/market/ticker",
                params={"symbol": symbol, "productType": "usdt-futures"},
                timeout=5,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.warning("Unable to fetch ticker for %s: %s", symbol, exc)
            return None

        data: Dict[str, str] = response.json().get("data", {})
        price_str = data.get("last")
        if price_str is None:
            return None
        try:
            return float(price_str)
        except ValueError:
            logger.debug("Invalid price payload for %s: %s", symbol, price_str)
            return None

    # --- Private endpoints ------------------------------------------------
    def place_order(
        self,
        symbol: str,
        side: str,
        size: float,
        price: Optional[float],
        leverage: int,
        client_order_id: Optional[str] = None,
    ) -> OrderResult:
        """Submit an order to Bitget.

        The implementation is a placeholder showing where the authenticated
        request should be made. Real REST signing is omitted to keep the
        example self-contained. Instead, the function sleeps briefly to mimic
        network latency and returns an :class:`OrderResult` structure.
        """

        logger.info(
            "Placing order symbol=%s side=%s size=%s price=%s leverage=%s",
            symbol,
            side,
            size,
            price,
            leverage,
        )
        time.sleep(0.1)
        return OrderResult(
            symbol=symbol,
            side=side,
            size=size,
            price=price or 0.0,
            leverage=leverage,
            client_order_id=client_order_id,
        )

    def close_position(self, symbol: str, side: str) -> None:
        """Close the active position. Placeholder for API integration."""

        logger.info("Closing %s position on %s", side, symbol)
        time.sleep(0.1)
