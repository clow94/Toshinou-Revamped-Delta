"""Utility helpers for computing take-profit levels."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TPManager:
    """Encapsulates the take-profit calculation rules."""

    def calculate_tp_price(self, entry_price: float, tp_percent: float, side: str) -> float:
        if tp_percent <= 0:
            return entry_price
        modifier = tp_percent / 100
        if side.upper() in {"BUY", "LONG"}:
            return entry_price * (1 + modifier)
        return entry_price * (1 - modifier)
