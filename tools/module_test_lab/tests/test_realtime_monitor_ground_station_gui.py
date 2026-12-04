"""Offline GUI regression tests for optional ground-station receiver."""
import json
import time

import pytest
from PySide6.QtWidgets import QApplication

from ground_station_ws_receiver import GroundStationWebSocketReceiver
from realtime_monitor_tab import RealtimeMonitorTab


@pytest.fixture
def tab(monkeypatch, tmp_path):
    app = QApplication.instance() or QApplication([])

    def fake_start(self, port=8080):
        assert port == 8080
        self._active = True

    monkeypatch.setattr(
        GroundStationWebSocketReceiver, "start", fake_start
    )

    widget = RealtimeMonitorTab()
    widget._journal_directory = tmp_path / 'journals'
    yield widget
    widget.close()
    app.processEvents()


def payload():
    return json.dumps({
        "serverTime": 1800000000000,
        "altitude": 30.5,
        "pressure": 1013.25,
        "baroValid": True,
        "accelX": 3.0,
        "accelY": 4.0,
        "accelZ": 0.0,
        "imuValid": True,
        "state": 3,
    })


def test_start_stop_buttons(tab):
    assert "今回の地上局" in tab.ws_start_button.text()

    tab.start_ws()

    assert tab._ws_receiver is not None
    assert not tab.ws_start_button.isEnabled()
    assert tab.ws_stop_button.isEnabled()

    tab.stop_ws()

    assert tab._ws_receiver is None
    assert tab.ws_start_button.isEnabled()
    assert not tab.ws_stop_button.isEnabled()


def test_other_sources_blocked(tab):
    tab.start_ws()
    tab.start_demo()
    tab.start_ros()

    assert not tab.timer.isActive()
    assert tab._ros_receiver is None

    tab.stop_ws()


def test_telemetry_reaches_graph(tab):
    tab.start_ws()
    tab._ws_receiver._on_text_message(payload())

    assert len(tab.samples) == 1
    assert tab.samples[0]["altitude_m"] == 30.5
    assert tab.samples[0]["accel_mps2"] == 5.0
    assert tab.samples[0]["pressure_pa"] == 101325.0
    assert tab.plot.samples
    assert tab.count_label.text() == "1"


def test_stop_preserves_data_and_prevents_mixing(tab):
    tab.start_ws()
    tab._ws_receiver._on_text_message(payload())
    tab.stop_ws()

    assert len(tab.samples) == 1

    tab.start_ros()
    assert tab._ros_receiver is None

    tab.start_ws()
    assert tab._ws_receiver is None


def test_clear_blocked_during_receiving(tab):
    tab.start_ws()
    tab._ws_receiver._on_text_message(payload())

    tab.clear_session()

    assert len(tab.samples) == 1
    assert "受信を停止" in tab.status_label.text()


def test_timeout_and_disconnect(tab):
    tab.start_ws()
    tab._ws_started_at = time.monotonic() - 3.0
    tab._update_ws_status()

    assert "2秒以上" in tab.status_label.text()

    tab._ws_receiver._on_disconnected()

    assert "接続が切れました" in tab.status_label.text()

    tab.stop_ws()
    assert tab._ws_receiver is None
