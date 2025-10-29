"""Tkinter GUI entry point for the Bitget futures bot."""

from __future__ import annotations

import json
import logging
import queue
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import tkinter as tk
from tkinter import messagebox, ttk

from bot import BotConfig, BotController, SymbolSettings, TradingViewWebhookServer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TkQueueHandler(logging.Handler):
    """Forward log entries to a queue processed by Tkinter."""

    def __init__(self, log_queue: "queue.Queue[str]") -> None:
        super().__init__()
        self.log_queue = log_queue

    def emit(self, record: logging.LogRecord) -> None:  # pragma: no cover - GUI integration
        msg = self.format(record)
        self.log_queue.put(msg)


class TradingBotGUI:
    def __init__(self, root: tk.Tk, config: Optional[BotConfig] = None) -> None:
        self.root = root
        self.root.title("Bitget Futures Bot")
        self.config = config or BotConfig()
        self.controller = BotController(self.config)
        self.server: TradingViewWebhookServer | None = None
        self.is_running = False

        self.event_queue: "queue.Queue[Tuple[str, Any, Any]]" = queue.Queue()
        self.log_queue: "queue.Queue[str]" = queue.Queue()

        handler = TkQueueHandler(self.log_queue)
        handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
        logging.getLogger().addHandler(handler)

        self._build_layout()
        self._schedule_updates()
        self._populate_from_config()

    # ------------------------------------------------------------------ GUI
    def _build_layout(self) -> None:
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.grid(row=0, column=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        # Settings frame --------------------------------------------------
        settings_frame = ttk.LabelFrame(main_frame, text="Symbol Settings")
        settings_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        ttk.Label(settings_frame, text="Symbol").grid(row=0, column=0, sticky="w")
        self.symbol_var = tk.StringVar(value="ETHUSDT")
        ttk.Entry(settings_frame, textvariable=self.symbol_var).grid(row=0, column=1, sticky="ew")

        ttk.Label(settings_frame, text="Leverage").grid(row=1, column=0, sticky="w")
        self.leverage_var = tk.IntVar(value=100)
        ttk.Entry(settings_frame, textvariable=self.leverage_var).grid(row=1, column=1, sticky="ew")

        ttk.Label(settings_frame, text="Entry Margin %").grid(row=2, column=0, sticky="w")
        self.margin_var = tk.DoubleVar(value=1.0)
        ttk.Entry(settings_frame, textvariable=self.margin_var).grid(row=2, column=1, sticky="ew")

        ttk.Label(settings_frame, text="TP %").grid(row=3, column=0, sticky="w")
        self.tp_var = tk.DoubleVar(value=0.5)
        ttk.Entry(settings_frame, textvariable=self.tp_var).grid(row=3, column=1, sticky="ew")

        ttk.Label(settings_frame, text="Max Additions").grid(row=4, column=0, sticky="w")
        self.max_additions_var = tk.IntVar(value=9)
        ttk.Entry(settings_frame, textvariable=self.max_additions_var).grid(row=4, column=1, sticky="ew")

        ttk.Label(settings_frame, text="Skip % (comma separated)").grid(row=5, column=0, sticky="w")
        self.skip_var = tk.StringVar(value=", ".join("{:.1f}".format(x) for x in self.config.get_symbol_settings("ETHUSDT").skip_percentages))
        ttk.Entry(settings_frame, textvariable=self.skip_var).grid(row=5, column=1, sticky="ew")

        ttk.Button(settings_frame, text="Apply Settings", command=self.apply_settings).grid(
            row=6, column=0, columnspan=2, sticky="ew", pady=5
        )

        for i in range(2):
            settings_frame.columnconfigure(i, weight=1)

        # Control frame ---------------------------------------------------
        control_frame = ttk.LabelFrame(main_frame, text="Controls")
        control_frame.grid(row=1, column=0, sticky="nsew", padx=(0, 10), pady=(10, 0))

        ttk.Label(control_frame, text="Webhook Host").grid(row=0, column=0, sticky="w")
        self.host_var = tk.StringVar(value=self.config.webhook_host)
        ttk.Entry(control_frame, textvariable=self.host_var).grid(row=0, column=1, sticky="ew")

        ttk.Label(control_frame, text="Webhook Port").grid(row=1, column=0, sticky="w")
        self.port_var = tk.IntVar(value=self.config.webhook_port)
        ttk.Entry(control_frame, textvariable=self.port_var).grid(row=1, column=1, sticky="ew")

        ttk.Label(control_frame, text="Ngrok Authtoken").grid(row=2, column=0, sticky="w")
        self.ngrok_var = tk.StringVar(value=self.config.ngrok_authtoken)
        ttk.Entry(control_frame, textvariable=self.ngrok_var).grid(row=2, column=1, sticky="ew")

        ttk.Button(control_frame, text="Start Bot", command=self.start_bot).grid(
            row=3, column=0, sticky="ew", pady=5
        )
        ttk.Button(control_frame, text="Stop Bot", command=self.stop_bot).grid(
            row=3, column=1, sticky="ew", pady=5
        )

        ttk.Label(control_frame, text="Public Webhook URL:").grid(row=4, column=0, sticky="w", pady=(10, 0))
        self.webhook_url_var = tk.StringVar(value="-")
        ttk.Entry(control_frame, textvariable=self.webhook_url_var, state="readonly").grid(
            row=4, column=1, sticky="ew", pady=(10, 0)
        )

        control_frame.columnconfigure(0, weight=1)
        control_frame.columnconfigure(1, weight=1)

        # Status frame ----------------------------------------------------
        status_frame = ttk.LabelFrame(main_frame, text="Status")
        status_frame.grid(row=0, column=1, rowspan=2, sticky="nsew")

        ttk.Label(status_frame, text="ETHUSDT Price:").grid(row=0, column=0, sticky="w")
        self.price_var = tk.StringVar(value="-")
        ttk.Label(status_frame, textvariable=self.price_var, font=("Segoe UI", 12, "bold")).grid(
            row=0, column=1, sticky="w"
        )

        columns = ("symbol", "side", "size", "avg", "tp")
        self.position_tree = ttk.Treeview(status_frame, columns=columns, show="headings", height=8)
        self.position_tree.heading("symbol", text="Symbol")
        self.position_tree.heading("side", text="Side")
        self.position_tree.heading("size", text="Size")
        self.position_tree.heading("avg", text="Avg Price")
        self.position_tree.heading("tp", text="TP Price")
        self.position_tree.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=5)

        status_frame.columnconfigure(0, weight=1)
        status_frame.columnconfigure(1, weight=1)
        status_frame.rowconfigure(1, weight=1)

        # Log frame -------------------------------------------------------
        log_frame = ttk.LabelFrame(main_frame, text="Activity Log")
        log_frame.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(10, 0))

        self.log_text = tk.Text(log_frame, height=10, state="disabled")
        self.log_text.pack(fill="both", expand=True)

        main_frame.rowconfigure(2, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)

    # --------------------------------------------------------------- Actions
    def _populate_from_config(self) -> None:
        default_symbol = next(iter(self.config.symbol_settings.keys()), "ETHUSDT")
        self.symbol_var.set(default_symbol)
        settings = self.config.get_symbol_settings(default_symbol)
        self.leverage_var.set(settings.leverage)
        self.margin_var.set(settings.entry_margin_percent)
        self.tp_var.set(settings.tp_percent)
        self.max_additions_var.set(settings.max_additions)
        self.skip_var.set(
            ", ".join(f"{value:.1f}" for value in settings.skip_percentages)
        )
        self.host_var.set(self.config.webhook_host)
        self.port_var.set(self.config.webhook_port)
        self.ngrok_var.set(self.config.ngrok_authtoken)

    def apply_settings(self) -> None:
        try:
            skip_values = self._parse_skip_percentages(self.skip_var.get())
        except ValueError as exc:
            messagebox.showerror("Invalid skip percentages", str(exc))
            return

        settings = SymbolSettings(
            leverage=self.leverage_var.get(),
            entry_margin_percent=self.margin_var.get(),
            tp_percent=self.tp_var.get(),
            max_additions=self.max_additions_var.get(),
            skip_percentages=skip_values,
        )
        symbol = self.symbol_var.get().upper()
        self.controller.update_symbol_settings(symbol, settings)
        messagebox.showinfo("Settings Updated", f"Settings saved for {symbol}")

    def start_bot(self) -> None:
        if self.is_running:
            messagebox.showinfo("Bot", "Bot is already running")
            return

        self.config.webhook_host = self.host_var.get()
        self.config.webhook_port = self.port_var.get()
        self.config.ngrok_authtoken = self.ngrok_var.get()

        def handler(payload: Dict[str, Any]) -> None:
            result = self.controller.handle_signal(payload)
            self.event_queue.put(("execution", payload, result))

        self.server = TradingViewWebhookServer(
            host=self.config.webhook_host,
            port=self.config.webhook_port,
            ngrok_authtoken=self.config.ngrok_authtoken,
            handler=handler,
        )
        self.server.start()
        self.is_running = True
        self.webhook_url_var.set(self.server.public_url or "-")
        messagebox.showinfo("Bot", "Webhook server started")

    def stop_bot(self) -> None:
        if not self.is_running:
            return
        if self.server:
            self.server.stop()
            self.server = None
        self.is_running = False
        self.webhook_url_var.set("-")
        messagebox.showinfo("Bot", "Webhook server stopped")

    def _parse_skip_percentages(self, value: str) -> List[float]:
        parts = [part.strip() for part in value.split(",") if part.strip()]
        if not parts:
            raise ValueError("At least one skip percentage is required")
        percentages = []
        for part in parts:
            try:
                percentages.append(float(part))
            except ValueError as exc:  # pragma: no cover - user input validation
                raise ValueError(f"Invalid percentage: {part}") from exc
        return percentages

    # ----------------------------------------------------------- Event loops
    def _schedule_updates(self) -> None:
        self.root.after(1_000, self._update_price)
        self.root.after(500, self._process_events)
        self.root.after(250, self._drain_logs)

    def _update_price(self) -> None:
        price = self.controller.fetch_price("ETHUSDT")
        if price is not None:
            self.price_var.set(f"{price:.2f}")
        else:
            self.price_var.set("-")
        self.root.after(5_000, self._update_price)

    def _process_events(self) -> None:
        try:
            while True:
                event = self.event_queue.get_nowait()
                self._handle_event(event)
        except queue.Empty:
            pass
        self.root.after(500, self._process_events)

    def _handle_event(self, event: Tuple[str, Any, Any]) -> None:
        event_type = event[0]
        if event_type == "execution":
            _, payload, result = event
            if result.accepted and result.position_summary:
                self._refresh_positions()
                tp_price = result.position_summary.get("tp_price")
                tp_display = f"{tp_price:.2f}" if tp_price else "-"
                self._log(
                    f"Order accepted for {payload.get('symbol')} - TP {tp_display}"
                )
            else:
                self._log(f"Order rejected: {result.reason}")

    def _refresh_positions(self) -> None:
        for item in self.position_tree.get_children():
            self.position_tree.delete(item)
        for position in self.controller.positions.snapshot():
            self.position_tree.insert(
                "",
                "end",
                values=(
                    position.symbol,
                    position.side,
                    f"{position.size:.4f}",
                    f"{position.average_price:.2f}",
                    "-" if position.tp_price is None else f"{position.tp_price:.2f}",
                ),
            )

    def _drain_logs(self) -> None:
        try:
            while True:
                message = self.log_queue.get_nowait()
                self._append_log(message)
        except queue.Empty:
            pass
        self.root.after(250, self._drain_logs)

    def _append_log(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message + "\n")
        self.log_text.configure(state="disabled")
        self.log_text.see("end")

    def _log(self, message: str) -> None:
        logger.info(message)

    # --------------------------------------------------------------- Cleanup
    def shutdown(self) -> None:
        if self.server:
            self.server.stop()


def load_config_from_file(path: Path) -> BotConfig:
    if not path.exists():
        return BotConfig()
    data = json.loads(path.read_text())
    config = BotConfig(
        api_key=data.get("api_key", ""),
        api_secret=data.get("api_secret", ""),
        passphrase=data.get("passphrase", ""),
        webhook_host=data.get("webhook_host", "0.0.0.0"),
        webhook_port=data.get("webhook_port", 8000),
        ngrok_authtoken=data.get("ngrok_authtoken", ""),
    )
    for symbol, payload in data.get("symbol_settings", {}).items():
        config.update_symbol_settings(
            symbol,
            SymbolSettings(
                leverage=payload.get("leverage", 100),
                tp_percent=payload.get("tp_percent", 0.5),
                entry_margin_percent=payload.get("entry_margin_percent", 1.0),
                max_additions=payload.get("max_additions", 9),
                skip_percentages=payload.get("skip_percentages")
                or SymbolSettings().skip_percentages,
            ),
        )
    return config


def save_config_to_file(path: Path, config: BotConfig) -> None:
    payload = {
        "api_key": config.api_key,
        "api_secret": config.api_secret,
        "passphrase": config.passphrase,
        "webhook_host": config.webhook_host,
        "webhook_port": config.webhook_port,
        "ngrok_authtoken": config.ngrok_authtoken,
        "symbol_settings": {
            symbol: {
                "leverage": settings.leverage,
                "tp_percent": settings.tp_percent,
                "entry_margin_percent": settings.entry_margin_percent,
                "max_additions": settings.max_additions,
                "skip_percentages": settings.skip_percentages,
            }
            for symbol, settings in config.symbol_settings.items()
        },
    }
    path.write_text(json.dumps(payload, indent=2))


def main() -> None:  # pragma: no cover - GUI entry point
    config_path = Path("bot_config.json")
    config = load_config_from_file(config_path)

    root = tk.Tk()
    app = TradingBotGUI(root, config=config)

    def on_close() -> None:
        app.shutdown()
        save_config_to_file(config_path, app.config)
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == "__main__":  # pragma: no cover - manual execution only
    main()
