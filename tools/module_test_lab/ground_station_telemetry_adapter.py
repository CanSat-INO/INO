"""Read-only adapter for ground station WebSocket telemetry.

No serial, radio, WebSocket or network operations occur here.
"""
from __future__ import annotations

import json
import math


MAX_MESSAGE_BYTES = 65536


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        result = float(value)
    except (OverflowError, ValueError):
        return None
    return result if math.isfinite(result) else None


class GroundStationTelemetryAdapter:
    """Convert decoded ground station telemetry to monitor samples."""

    def __init__(self):
        self._first_server_ms = None
        self._last_server_ms = None

    def reset(self):
        self._first_server_ms = None
        self._last_server_ms = None

    def parse(self, message):
        if isinstance(message, bytes):
            if len(message) > MAX_MESSAGE_BYTES:
                return None
            try:
                message = message.decode("utf-8")
            except UnicodeDecodeError:
                return None

        if isinstance(message, str):
            if len(message.encode("utf-8")) > MAX_MESSAGE_BYTES:
                return None
            try:
                data = json.loads(message)
            except (ValueError, UnicodeDecodeError):
                return None
        elif isinstance(message, dict):
            data = message
        else:
            return None

        if not isinstance(data, dict):
            return None

        server_ms = _number(data.get("serverTime"))
        if server_ms is None or server_ms < 1_000_000_000_000:
            return None

        # Ignore control/event objects, out-of-order telemetry and
        # packets without recognizable telemetry fields.
        if not any(
            key in data
            for key in ("altitude", "pressure", "accelX", "state")
        ):
            return None

        if (
            self._last_server_ms is not None
            and server_ms < self._last_server_ms
        ):
            return None

        baro_valid = data.get("baroValid") is True
        imu_valid = data.get("imuValid") is True

        altitude = (
            _number(data.get("altitude"))
            if baro_valid else None
        )

        pressure_hpa = (
            _number(data.get("pressure"))
            if baro_valid else None
        )
        pressure_pa = (
            pressure_hpa * 100.0
            if pressure_hpa is not None and pressure_hpa > 0
            else None
        )

        accel = None
        if imu_valid:
            components = [
                _number(data.get("accelX")),
                _number(data.get("accelY")),
                _number(data.get("accelZ")),
            ]
            if all(value is not None for value in components):
                accel = math.hypot(*components)

        state = data.get("state")
        if (
            isinstance(state, int)
            and not isinstance(state, bool)
            and 0 <= state <= 7
        ):
            phase = f"state={state}"
        else:
            phase = "未取得"

        if (
            altitude is None
            and pressure_pa is None
            and accel is None
            and phase == "未取得"
        ):
            return None

        if self._first_server_ms is None:
            self._first_server_ms = server_ms

        self._last_server_ms = server_ms

        return {
            "time_s": (server_ms - self._first_server_ms) / 1000.0,
            "altitude_m": altitude,
            "accel_mps2": accel,
            "pressure_pa": pressure_pa,
            "phase": phase,
            "source": "ground_station/websocket",
        }
