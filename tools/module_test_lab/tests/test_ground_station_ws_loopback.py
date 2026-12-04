"""WebSocket integration test using only IPv4 loopback.

Does not start the ground station, contact hardware,
or send any application commands.
"""
import json

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtNetwork import QHostAddress
from PySide6.QtWebSockets import QWebSocketServer

from ground_station_ws_receiver import (
    GroundStationWebSocketReceiver,
)


def test_local_websocket_receives_telemetry():
    app = QApplication.instance() or QApplication([])

    server = QWebSocketServer(
        "CanSat-lab isolated test",
        QWebSocketServer.SslMode.NonSecureMode,
    )

    assert server.listen(QHostAddress("127.0.0.1"), 0)

    # Only the operating system's loopback address is used.
    port = server.serverPort()
    assert port > 0
    assert server.serverAddress().isLoopback()

    receiver = GroundStationWebSocketReceiver()
    received = []
    upstream_messages = []
    peers = []

    event_loop = QEventLoop()
    timeout = QTimer()
    timeout.setSingleShot(True)
    timeout.timeout.connect(event_loop.quit)

    test_packet = {
        "serverTime": 1800000000000,
        "altitude": 24.0,
        "pressure": 1000.0,
        "baroValid": True,
        "accelX": 3.0,
        "accelY": 4.0,
        "accelZ": 0.0,
        "imuValid": True,
        "state": 3,
    }

    def on_new_connection():
        peer = server.nextPendingConnection()
        assert peer is not None

        peers.append(peer)

        # Detect any application messages sent back by the GUI.
        peer.textMessageReceived.connect(
            upstream_messages.append
        )

        peer.sendTextMessage(json.dumps(test_packet))

    def on_sample(sample):
        received.append(sample)
        event_loop.quit()

    server.newConnection.connect(on_new_connection)
    receiver.sample_ready.connect(on_sample)

    try:
        timeout.start(4000)
        receiver.start(port)
        event_loop.exec()

        assert received, "4秒以内に受信できませんでした"

        sample = received[0]

        assert sample["altitude_m"] == 24.0
        assert sample["pressure_pa"] == 100000.0
        assert sample["accel_mps2"] == 5.0
        assert sample["phase"] == "state=3"
        assert sample["source"] == (
            "ground_station/websocket"
        )

        assert upstream_messages == [], (
            "クライアントから予期しない送信がありました"
        )

    finally:
        timeout.stop()
        receiver.close()

        for peer in peers:
            peer.close()

        server.close()
        app.processEvents()
