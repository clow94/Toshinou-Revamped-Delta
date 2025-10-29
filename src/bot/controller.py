"""Core trading logic triggered by the webhook server."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Dict, Optional

from .bitget_client import BitgetClient
from .config import BotConfig, SymbolSettings
from .position_manager import PositionManager

logger = logging.getLogger(__name__)


@dataclass
class ExecutionResult:
    accepted: bool
    reason: str = ""
    position_summary: Optional[Dict[str, Any]] = None


class BotController:
    """Coordinates between the Bitget client, position manager, and GUI."""

    def __init__(self, config: BotConfig) -> None:
        self.config = config
        self.client = BitgetClient(config.api_key, config.api_secret, config.passphrase)
        self.positions = PositionManager()

    def handle_signal(self, payload: Dict[str, Any]) -> ExecutionResult:
        logger.debug("Received payload: %s", payload)

        symbol = payload.get("symbol", "ETHUSDT").upper()
        side = payload.get("side", "BUY").upper()
        settings = self.config.get_symbol_settings(symbol)
        price = float(payload.get("price")) if payload.get("price") else None
        quantity = self._resolve_quantity(payload, price, settings)

        if price is None:
            ticker = self.client.get_ticker_price(symbol)
            if ticker is None:
                return ExecutionResult(False, reason="Price not provided and ticker unavailable")
            price = ticker

        if not self.positions.can_add_position(symbol, side, price, settings):
            return ExecutionResult(False, reason="Skip rule prevented scaling")

        if quantity <= 0:
            return ExecutionResult(False, reason="Quantity must be positive")

        self.client.place_order(
            symbol=symbol,
            side=side,
            size=quantity,
            price=price,
            leverage=settings.leverage,
        )

        position = self.positions.register_entry(symbol, side, price, quantity, settings)
        summary = {
            "symbol": position.symbol,
            "side": position.side,
            "size": position.size,
            "average_price": position.average_price,
            "tp_price": position.tp_price,
            "entries": position.entries,
        }
        return ExecutionResult(True, position_summary=summary)

    def close_position(self, symbol: str, side: str) -> None:
        self.client.close_position(symbol, side)
        self.positions.clear_position(symbol, side)

    # -- Settings ----------------------------------------------------------
    def update_symbol_settings(self, symbol: str, settings: SymbolSettings) -> None:
        self.config.update_symbol_settings(symbol, settings)

    def fetch_price(self, symbol: str) -> Optional[float]:
        return self.client.get_ticker_price(symbol)

    def _resolve_quantity(
        self, payload: Dict[str, Any], price: float, settings: SymbolSettings
    ) -> float:
        raw_quantity = payload.get("quantity")
        if raw_quantity is not None:
            try:
                return float(raw_quantity)
            except (TypeError, ValueError):
                logger.warning("Invalid quantity provided: %s", raw_quantity)

        balance_candidates = [
            payload.get("balance"),
            payload.get("equity"),
            payload.get("available_margin"),
        ]
        for candidate in balance_candidates:
            if candidate is None:
                continue
            try:
                balance = float(candidate)
            except (TypeError, ValueError):
                continue
            if balance <= 0:
                continue
            portion = balance * (settings.entry_margin_percent / 100)
            if price > 0:
                return portion / price
            return portion

        # Fallback: interpret the percentage as contract size expressed in lots.
        return settings.entry_margin_percent / 100
