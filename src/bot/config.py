"""Configuration models for the Bitget futures bot."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Dict, List


DEFAULT_SKIP_RULE = [
    0.2,
    0.2,
    0.2,
    0.4,
    0.4,
    0.4,
    0.6,
    0.6,
    0.6,
]


@dataclass
class SymbolSettings:
    """Per-symbol configuration used when submitting orders.

    Attributes
    ----------
    leverage:
        Leverage applied to every order. Bitget supports up to 125x on
        selected contracts; the strategy defaults to 100x as requested.
    tp_percent:
        Take-profit distance in percent. A value of ``0.5`` means that the
        take profit will be placed 0.5% away from the average entry price.
    entry_margin_percent:
        Portion of the total account balance to allocate per initial entry.
    max_additions:
        Maximum number of add-on orders allowed after the initial entry.
    skip_percentages:
        Distance rules for consecutive add-ons. The *n*-th entry requires the
        current price to be at least ``skip_percentages[n - 1]`` percent away
        from the previous add-on price. If ``n`` exceeds the size of the list,
        the last value will be reused.
    """

    leverage: int = 100
    tp_percent: float = 0.5
    entry_margin_percent: float = 1.0
    max_additions: int = 9
    skip_percentages: List[float] = field(default_factory=lambda: DEFAULT_SKIP_RULE.copy())

    def with_updates(self, **kwargs: float | int | List[float]) -> "SymbolSettings":
        """Return a new ``SymbolSettings`` instance with updated fields."""

        return replace(self, **kwargs)


@dataclass
class BotConfig:
    """Container for top-level settings consumed by the GUI and controller."""

    api_key: str = ""
    api_secret: str = ""
    passphrase: str = ""
    symbol_settings: Dict[str, SymbolSettings] = field(
        default_factory=lambda: {"ETHUSDT": SymbolSettings()}
    )
    webhook_host: str = "0.0.0.0"
    webhook_port: int = 8000
    ngrok_authtoken: str = ""

    def update_symbol_settings(self, symbol: str, settings: SymbolSettings) -> None:
        self.symbol_settings[symbol.upper()] = settings

    def get_symbol_settings(self, symbol: str) -> SymbolSettings:
        return self.symbol_settings.setdefault(symbol.upper(), SymbolSettings())
