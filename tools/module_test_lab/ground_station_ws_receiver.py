"""Receive ground station telemetry over loopback WebSocket.

Read-only client:
- Never sends commands.
- Never starts the ground station.
- Only connects to 127.0.0.1.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtWebSockets import QWebSocket

from ground_station_telemetry_adapter import (
    GroundStationTelemetryAdapter,
    MAX_MESSAGE_BYTES,
)


class GroundStationWebSocketReceiver(QObject):
    sample_ready = Signal(dict)
    status_changed = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.adapter = GroundStationTelemetryAdapter()
        self.socket = QWebSocket()
        self.socket.setParent(self)

        self._active = False

        # Prevent oversized messages from exhausting memory.
        if hasattr(
            self.socket,
            "setMaxAllowedIncomingMessageSize",
        ):
            self.socket.setMaxAllowedIncomingMessageSize(
                MAX_MESSAGE_BYTES
            )

        self.socket.connected.connect(
            self._on_connected
        )
        self.socket.disconnected.connect(
            self._on_disconnected
        )
        self.socket.textMessageReceived.connect(
            self._on_text_message
        )
        self.socket.errorOccurred.connect(
            self._on_error
        )

    @property
    def active(self):
        return self._active

    def start(self, port=8080):
        """Connect to an explicitly local server only."""
        if (
            isinstance(port, bool)
            or not isinstance(port, int)
            or not 1 <= port <= 65535
        ):
            raise ValueError("Invalid local WebSocket port")

        if self._active:
            return

        self.adapter.reset()
        self._active = True

        self.status_changed.emit(
            "地上局へ接続中｜127.0.0.1｜受信専用"
        )

        self.socket.open(
            QUrl(f"ws://127.0.0.1:{port}")
        )

    def stop(self):
        """Disconnect without sending any application data."""
        self._active = False
        self.socket.close()
        self.status_changed.emit(
            "地上局受信停止｜最終受信値を保持"
        )

    def _on_connected(self):
        if self._active:
            self.status_changed.emit(
                "地上局に接続｜テレメトリ待機中"
            )

    def _on_disconnected(self):
        if self._active:
            self._active = False
            self.status_changed.emit(
                "地上局との接続が切れました"
            )

    def _on_text_message(self, message):
        if not self._active:
            return

        sample = self.adapter.parse(message)

        if sample is not None:
            self.sample_ready.emit(sample)

    def _on_error(self, _error):
        if self._active:
            self.error_occurred.emit(
                "地上局WebSocket通信エラー"
            )

    def close(self):
        self.stop()
