"""Webhook server receiving TradingView alerts."""

from __future__ import annotations

import json
import logging
import threading
from typing import Any, Callable, Optional

from flask import Flask, jsonify, request

try:  # pragma: no cover - optional dependency
    from pyngrok import conf, ngrok
except Exception:  # pragma: no cover - handled gracefully at runtime
    conf = None  # type: ignore
    ngrok = None  # type: ignore

logger = logging.getLogger(__name__)


class TradingViewWebhookServer:
    """Starts a Flask application in a background thread."""

    def __init__(
        self,
        host: str,
        port: int,
        ngrok_authtoken: str,
        handler: Callable[[dict[str, Any]], None],
    ) -> None:
        self.host = host
        self.port = port
        self.ngrok_authtoken = ngrok_authtoken
        self._handler = handler
        self._app = Flask(__name__)
        self._server: Optional[threading.Thread] = None
        self._http_server = None
        self._tunnel = None
        self._configure_routes()

    def _configure_routes(self) -> None:
        @self._app.route("/webhook", methods=["POST"])
        def webhook() -> Any:
            payload = request.get_json(force=True, silent=True)
            if payload is None:
                try:
                    payload = json.loads(request.data.decode("utf-8"))
                except json.JSONDecodeError:
                    return jsonify({"status": "error", "message": "Invalid JSON"}), 400
            threading.Thread(
                target=self._handler,
                args=(payload,),
                daemon=True,
            ).start()
            return jsonify({"status": "ok"})

    def start(self) -> None:
        if self._server and self._server.is_alive():
            return

        from werkzeug.serving import make_server

        self._http_server = make_server(self.host, self.port, self._app)
        self._server = threading.Thread(target=self._http_server.serve_forever, daemon=True)
        self._server.start()
        logger.info("Webhook server listening on http://%s:%s/webhook", self.host, self.port)

        if self.ngrok_authtoken and ngrok is not None and conf is not None:
            try:
                conf.get_default().auth_token = self.ngrok_authtoken
                self._tunnel = ngrok.connect(addr=self.port, proto="http")
                logger.info("Ngrok tunnel established: %s", self._tunnel.public_url)
            except Exception as exc:  # pragma: no cover - optional path
                logger.warning("Unable to start ngrok tunnel: %s", exc)

    def stop(self) -> None:
        if self._http_server:
            self._http_server.shutdown()
            self._http_server = None
        if self._server:
            self._server.join(timeout=2)
            self._server = None
        if self._tunnel is not None and ngrok is not None:
            try:
                ngrok.disconnect(self._tunnel.public_url)
            except Exception:  # pragma: no cover - best effort shutdown
                pass
            self._tunnel = None
        logger.info("Webhook server stopped")

    @property
    def public_url(self) -> Optional[str]:
        if self._tunnel is not None:
            return self._tunnel.public_url
        if self._http_server is not None:
            return f"http://{self.host}:{self.port}/webhook"
        return None
