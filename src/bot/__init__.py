"""Trading bot package for Bitget futures automation."""

from .config import BotConfig, SymbolSettings
from .bitget_client import BitgetClient
from .position_manager import PositionManager
from .tp_manager import TPManager
from .webhook_server import TradingViewWebhookServer
from .controller import BotController

__all__ = [
    "BotConfig",
    "SymbolSettings",
    "BitgetClient",
    "PositionManager",
    "TPManager",
    "TradingViewWebhookServer",
    "BotController",
]
