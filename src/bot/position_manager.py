"""In-memory position tracking and skip-rule validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .config import SymbolSettings
from .tp_manager import TPManager


@dataclass
class Position:
    symbol: str
    side: str
    size: float = 0.0
    entries: List[Tuple[float, float]] = field(default_factory=list)
    average_price: float = 0.0
    tp_price: Optional[float] = None

    def register_entry(self, price: float, quantity: float) -> None:
        self.entries.append((price, quantity))
        total_size = sum(qty for _, qty in self.entries)
        self.size = total_size
        if self.size <= 0:
            self.average_price = 0.0
            return
        notional = sum(price * qty for price, qty in self.entries)
        if total_size:
            self.average_price = notional / total_size


class PositionManager:
    """Keeps track of open positions and validates scaling rules."""

    def __init__(self) -> None:
        self._positions: Dict[tuple[str, str], Position] = {}
        self.tp_manager = TPManager()

    def get_position(self, symbol: str, side: str) -> Optional[Position]:
        return self._positions.get((symbol.upper(), side.upper()))

    def ensure_position(self, symbol: str, side: str) -> Position:
        key = (symbol.upper(), side.upper())
        if key not in self._positions:
            self._positions[key] = Position(symbol=key[0], side=key[1])
        return self._positions[key]

    def clear_position(self, symbol: str, side: str) -> None:
        self._positions.pop((symbol.upper(), side.upper()), None)

    # --- Skip rules -------------------------------------------------------
    def can_add_position(self, symbol: str, side: str, price: float, settings: SymbolSettings) -> bool:
        position = self.get_position(symbol, side)
        if position is None:
            return True

        total_entries = len(position.entries)
        if total_entries - 1 >= settings.max_additions:
            return False

        if not position.entries:
            return True

        last_price = position.entries[-1][0]
        required_distance = self._required_distance(total_entries, settings)
        actual_distance = abs(price - last_price) / last_price * 100
        return actual_distance >= required_distance

    def register_entry(
        self,
        symbol: str,
        side: str,
        price: float,
        quantity: float,
        settings: SymbolSettings,
    ) -> Position:
        position = self.ensure_position(symbol, side)
        position.register_entry(price, quantity)
        position.tp_price = self.tp_manager.calculate_tp_price(
            entry_price=position.average_price,
            tp_percent=settings.tp_percent,
            side=side,
        )
        return position

    def _required_distance(self, addition_number: int, settings: SymbolSettings) -> float:
        if not settings.skip_percentages:
            return 0.0
        index = min(addition_number - 1, len(settings.skip_percentages) - 1)
        return settings.skip_percentages[index]

    def snapshot(self) -> List[Position]:
        return list(self._positions.values())
