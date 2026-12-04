import json

import pytest

from PySide6.QtWidgets import QApplication
from PySide6.QtNetwork import QAbstractSocket

from ground_station_ws_receiver import (
    GroundStationWebSocketReceiver,
)


@pytest.fixture(scope="module")
def app():
    return (
        QApplication.instance()
        or QApplication([])
    )


def packet():
    return json.dumps({
        "serverTime": 1800000000000,
        "altitude": 24.0,
        "pressure": 1000.0,
        "baroValid": True,
        "accelX": 3.0,
        "accelY": 4.0,
        "accelZ": 0.0,
        "imuValid": True,
        "state": 3,
    })


def test_constructor_does_not_connect(app):
    receiver = GroundStationWebSocketReceiver()

    assert not receiver.active
    assert receiver.socket.state() == (
        QAbstractSocket.SocketState.UnconnectedState
    )

    receiver.close()


def test_valid_message_emits_sample(app):
    receiver = GroundStationWebSocketReceiver()
    received = []

    receiver.sample_ready.connect(received.append)

    # Test the receive handler without opening a socket.
    receiver._active = True
    receiver._on_text_message(packet())

    assert len(received) == 1
    assert received[0]["altitude_m"] == 24.0
    assert received[0]["accel_mps2"] == 5.0
    assert received[0]["pressure_pa"] == 100000.0
    assert received[0]["source"] == (
        "ground_station/websocket"
    )

    receiver.close()


def test_invalid_json_is_ignored(app):
    receiver = GroundStationWebSocketReceiver()
    received = []

    receiver.sample_ready.connect(received.append)

    receiver._active = True
    receiver._on_text_message("{invalid json")

    assert received == []

    receiver.close()


def test_stopped_receiver_ignores_messages(app):
    receiver = GroundStationWebSocketReceiver()
    received = []

    receiver.sample_ready.connect(received.append)
    receiver._on_text_message(packet())

    assert received == []

    receiver.close()


def test_invalid_port_rejected_without_connection(app):
    receiver = GroundStationWebSocketReceiver()

    for invalid in (
        0, 65536, -1, True,
        "ws://example.com:8080",
    ):
        with pytest.raises(ValueError):
            receiver.start(invalid)

    assert not receiver.active
    assert receiver.socket.state() == (
        QAbstractSocket.SocketState.UnconnectedState
    )

    receiver.close()
