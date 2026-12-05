"""Offline real-time telemetry monitor prototype."""

import csv
import math
import time

from PySide6.QtCore import Qt, QPointF, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


from PySide6.QtCore import Qt as _PlotQt

class LiveTelemetryPlot(QWidget):
    """Plot recent altitude and acceleration without extra packages."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.samples = []
        self.setMinimumSize(400, 300)

    def set_samples(self, samples):
        self.samples = list(samples[-240:])
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor("#0f172a"))

        if not self.samples:
            painter.setPen(QColor("#94a3b8"))
            painter.drawText(
                self.rect(),
                Qt.AlignCenter,
                "模擬データを開始するとグラフが表示されます",
            )
            painter.end()
            return

        width = self.width()
        height = self.height()
        left = 68
        right = 22
        graph_width = max(100, width - left - right)
        graph_height = max(60, (height - 100) / 2)

        first_time = self.samples[0]["time_s"]
        last_time = self.samples[-1]["time_s"]
        time_span = max(1.0, last_time - first_time)

        channels = (
            ("altitude_m", "高度 (m)", "#2476c8"),
            ("accel_mps2", "加速度 (m/s²)", "#19856c"),
        )

        for index, (key, title, color) in enumerate(channels):
            top = 27 + index * (graph_height + 43)
            values = [
                float(s[key])
                for s in self.samples
                if s.get(key) is not None
            ]

            if not values:
                painter.setPen(QColor("#94a3b8"))
                painter.drawText(
                    left + 12,
                    int(top + graph_height / 2),
                    "未取得",
                )
                continue

            minimum = min(values)
            maximum = max(values)
            span = max(1.0, maximum - minimum)
            minimum -= span * 0.12
            maximum += span * 0.12

            painter.setPen(QColor("#e2e8f0"))
            painter.drawText(left, int(top - 9), title)

            painter.setPen(QPen(QColor("#334155"), 1))
            for step in range(5):
                y = top + graph_height * step / 4
                painter.drawLine(
                    QPointF(left, y),
                    QPointF(left + graph_width, y),
                )

            # Final high-contrast graph style
            plot_colors = {
                "altitude_m": ("#38bdf8", 3.4),
                "accel_mps2": ("#2dd4bf", 3.2),
            }

            stroke_color, stroke_width = (
                plot_colors.get(key, (color, 3.0))
            )

            pen = QPen(
                QColor(stroke_color),
                stroke_width,
            )
            pen.setCapStyle(
                _PlotQt.PenCapStyle.RoundCap
            )
            pen.setJoinStyle(
                _PlotQt.PenJoinStyle.RoundJoin
            )

            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing,
                True,
            )
            painter.setPen(pen)
            previous = None

            for sample in self.samples:
                value = sample.get(key)

                if value is None:
                    previous = None
                    continue

                x = left + graph_width * (
                    (sample["time_s"] - first_time) / time_span
                )
                y = top + graph_height * (
                    1 - (value - minimum) / (maximum - minimum)
                )
                point = QPointF(x, y)

                if previous is not None:
                    painter.drawLine(previous, point)

                previous = point

            painter.setPen(QColor("#cbd5e1"))
            painter.drawText(
                5, int(top + 12), f"{maximum:.1f}"
            )
            painter.drawText(
                5, int(top + graph_height), f"{minimum:.1f}"
            )
            painter.drawText(
                left,
                int(top + graph_height + 17),
                f"{first_time:.1f} s",
            )
            painter.drawText(
                int(left + graph_width - 55),
                int(top + graph_height + 17),
                f"{last_time:.1f} s",
            )

        painter.end()


from pathlib import Path
import sqlite3

class RealtimeMonitorTab(QWidget):
    """Offline demo now; future data sources can call push_sample()."""

    FIELDS = (
        "time_s",
        "altitude_m",
        "accel_mps2",
        "pressure_pa",
        "phase",
        "source",
    )

    def __init__(self, parent=None):
        super().__init__(parent)

        self.samples = []
        self._sample_total = 0
        self._journal = None
        self._storage_error = None
        self._journal_directory = (
            Path.home() / '.local' / 'share' /
            'cansat-lab' / 'telemetry-sessions'
        )
        self.demo_time = 0.0
        self._session_mode = None
        self._ros_receiver = None
        self._ros_started_at = None
        self._ros_last_receive = None
        self._ros_error = None
        self._ws_receiver = None
        self._ws_last_receive = None
        self._ws_started_at = None
        self._ws_error = None

        self._ros_watchdog = QTimer(self)
        self._ros_watchdog.setInterval(500)
        self._ros_watchdog.timeout.connect(self._update_ros_status)

        self._ws_watchdog = QTimer(self)
        self._ws_watchdog.setInterval(500)
        self._ws_watchdog.timeout.connect(self._update_ws_status)

        self.timer = QTimer(self)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self._tick_demo)

        layout = QVBoxLayout(self)

        title = QLabel("リアルタイムモニター")
        font = title.font()
        font.setPointSize(15)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)

        notice = QLabel(
            "模擬データ・ROS 2（Gazebo）・ローカル地上局WebSocketに対応。"
            "TWELITE実機との通信互換性は未検証です。"
        )
        notice.setWordWrap(True)
        layout.addWidget(notice)

        self.status_label = QLabel(
            "停止中｜入力：模擬データ（実機未接続）"
        )
        layout.addWidget(self.status_label)

        self.source_label = QLabel("データ元：未取得")
        self.source_label.setWordWrap(True)
        layout.addWidget(self.source_label)
        self.journal_path_label = QLabel(
            "自動記録：最初の受信時に開始"
        )
        self.journal_path_label.setWordWrap(True)
        layout.addWidget(self.journal_path_label)

        values = QGridLayout()
        self.altitude_label = QLabel("—")
        self.accel_label = QLabel("—")
        self.pressure_label = QLabel("—")
        self.phase_label = QLabel("—")
        self.count_label = QLabel("0")

        entries = (
            ("高度", self.altitude_label),
            ("加速度", self.accel_label),
            ("気圧", self.pressure_label),
            ("フェーズ", self.phase_label),
            ("受信サンプル数", self.count_label),
        )

        for index, (name, value) in enumerate(entries):
            row, column = divmod(index, 2)
            values.addWidget(
                QLabel(name), row, column * 2
            )
            values.addWidget(
                value, row, column * 2 + 1
            )

        layout.addLayout(values)

        controls = QHBoxLayout()
        self.start_button = QPushButton("模擬データ開始")
        self.stop_button = QPushButton("停止")
        self.ros_start_button = QPushButton("ROS 2受信開始")
        self.ros_stop_button = QPushButton("ROS 2受信停止")
        self.ws_start_button = QPushButton("今回の地上局（WS）開始")
        self.ws_stop_button = QPushButton("今回の地上局（WS）停止")
        self.save_button = QPushButton("CSV保存…")
        self.clear_button = QPushButton("記録クリア…")

        self.stop_button.setEnabled(False)
        self.ros_stop_button.setEnabled(False)
        self.ws_stop_button.setEnabled(False)

        for button in (
            self.start_button, self.stop_button,
            self.ros_start_button, self.ros_stop_button,
            self.save_button, self.clear_button,
        ):
            controls.addWidget(button)

        layout.addLayout(controls)

        ws_controls = QHBoxLayout()
        ws_controls.addWidget(self.ws_start_button)
        ws_controls.addWidget(self.ws_stop_button)
        layout.addLayout(ws_controls)

        self.plot = LiveTelemetryPlot(self)
        layout.addWidget(self.plot, 1)

        self.start_button.clicked.connect(self.start_demo)
        self.stop_button.clicked.connect(self.stop_demo)
        self.ros_start_button.clicked.connect(self.start_ros)
        self.ros_stop_button.clicked.connect(self.stop_ros)
        self.ws_start_button.clicked.connect(self.start_ws)
        self.ws_stop_button.clicked.connect(self.stop_ws)
        self.save_button.clicked.connect(self.save_csv)
        self.clear_button.clicked.connect(self.clear_session)


    def _store_record(self, record):
        """Persist a validated record before displaying it."""
        if self._storage_error is not None:
            return False

        try:
            if self._journal is None:
                from telemetry_session_journal import (
                    TelemetrySessionJournal,
                )
                self._journal = TelemetrySessionJournal(
                    self._journal_directory
                )
                self.journal_path_label.setText(
                    "自動記録：" + str(self._journal.path)
                )

            self._journal.append(record)

        except (OSError, sqlite3.Error, ValueError) as exc:
            message = (
                "記録失敗のため受信を停止しました｜"
                + type(exc).__name__
            )
            self._storage_error = message
            self.timer.stop()
            self.stop_button.setEnabled(False)

            if self._ros_receiver is not None:
                self._ros_error = message
                self.stop_ros()

            if self._ws_receiver is not None:
                self.stop_ws()

            self.status_label.setText(message)
            return False

        return True

    def push_sample(self, sample):
        """Accept a normalized telemetry record from any future source."""

        record = {
            field: sample[field] for field in self.FIELDS
        }

        # Time is always required.
        if isinstance(record["time_s"], bool):
            raise ValueError("Invalid telemetry time_s")

        try:
            record["time_s"] = float(record["time_s"])
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Invalid telemetry time_s") from exc

        if (
            not math.isfinite(record["time_s"])
            or record["time_s"] < 0
        ):
            raise ValueError("Invalid telemetry time_s")

        # Measurements may be absent, but never infinite or NaN.
        for key in ("altitude_m", "accel_mps2", "pressure_pa"):
            value = record[key]

            if value is None:
                continue

            if isinstance(value, bool):
                raise ValueError(f"Invalid telemetry value: {key}")

            try:
                record[key] = float(value)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError(
                    f"Invalid telemetry value: {key}"
                ) from exc

            if not math.isfinite(record[key]):
                raise ValueError(f"Invalid telemetry value: {key}")

        record["phase"] = str(record["phase"])
        record["source"] = str(record["source"])

        if not self._store_record(record):
            return False

        self._sample_total += 1
        self.samples.append(record)
        if len(self.samples) > 240:
            del self.samples[:-240]
        self.plot.set_samples(self.samples)

        self.altitude_label.setText(
            f"{record['altitude_m']:.2f} m"
            if record["altitude_m"] is not None
            else "未取得"
        )
        self.accel_label.setText(
            f"{record['accel_mps2']:.2f} m/s²"
            if record["accel_mps2"] is not None
            else "未取得"
        )
        self.pressure_label.setText(
            f"{record['pressure_pa']:.0f} Pa"
            if record["pressure_pa"] is not None
            else "未取得"
        )
        self.phase_label.setText(record["phase"])
        self.count_label.setText(str(self._sample_total))
        self.source_label.setText(
            "データ元：" + record["source"]
        )
        return True


    def start_ws(self):
        if self._storage_error is not None:
            self.status_label.setText(
                "記録エラー：記録を確認し、停止後にクリアしてください"
            )
            return
        if (
            self._ws_receiver is not None
            or self._ros_receiver is not None
            or self.timer.isActive()
        ):
            return

        if self.samples:
            self.status_label.setText(
                "既存記録があります。CSV保存後、記録クリアしてください。"
            )
            return

        from ground_station_ws_receiver import (
            GroundStationWebSocketReceiver,
        )

        receiver = GroundStationWebSocketReceiver(self)
        self._ws_receiver = receiver
        self._session_mode = "ws"
        self._ws_started_at = time.monotonic()
        self._ws_last_receive = None
        self._ws_error = None

        receiver.sample_ready.connect(self._on_ws_sample)
        receiver.status_changed.connect(self._on_ws_status)
        receiver.error_occurred.connect(self._on_ws_error)

        self.start_button.setEnabled(False)
        self.ros_start_button.setEnabled(False)
        self.ws_start_button.setEnabled(False)
        self.ws_stop_button.setEnabled(True)

        self._ws_watchdog.start()
        receiver.start(port=8080)

    def stop_ws(self):
        receiver = self._ws_receiver
        if receiver is None:
            return

        self._ws_receiver = None
        self._ws_watchdog.stop()
        receiver.close()
        receiver.deleteLater()

        self.start_button.setEnabled(True)
        self.ros_start_button.setEnabled(True)
        self.ws_start_button.setEnabled(True)
        self.ws_stop_button.setEnabled(False)
        self.status_label.setText(
            "地上局受信停止｜最終受信値を表示"
        )

    def _on_ws_sample(self, record):
        receiver = self._ws_receiver
        if receiver is None or not receiver.active:
            return

        try:
            if not self.push_sample(record):
                return
        except (ValueError, TypeError, KeyError) as exc:
            self.status_label.setText(
                "地上局データが不正: " + str(exc)
            )
            return

        self._ws_last_receive = time.monotonic()
        self._ws_error = None
        self.status_label.setText(
            "地上局WebSocket受信中｜実機互換性未検証"
        )

    def _on_ws_status(self, message):
        if self._ws_receiver is not None:
            if self._ws_error is None:
                self.status_label.setText(message)

    def _on_ws_error(self, message):
        if self._ws_receiver is not None:
            self._ws_error = message
            self.status_label.setText(message)

    def _update_ws_status(self):
        receiver = self._ws_receiver
        if (
            receiver is None
            or not receiver.active
            or self._ws_error is not None
        ):
            return

        latest = (
            self._ws_last_receive
            if self._ws_last_receive is not None
            else self._ws_started_at
        )

        if latest is None:
            return

        if time.monotonic() - latest >= 2.0:
            if self._ws_last_receive is None:
                self.status_label.setText(
                    "地上局待機中｜2秒以上データ未受信"
                )
            else:
                self.status_label.setText(
                    "地上局受信タイムアウト｜数値は最終受信値"
                )

    def start_ros(self):
        if self._storage_error is not None:
            self.status_label.setText(
                "記録エラー：記録を確認し、停止後にクリアしてください"
            )
            return
        if (
            self._ros_receiver is not None
            or self.timer.isActive()
            or self._ws_receiver is not None
        ):
            return

        if self.samples:
            self.status_label.setText(
                "既存記録があります。CSV保存後、記録クリアしてください。"
            )
            return

        from bench_ros_receiver import BenchRosReceiver

        self._session_mode = "ros"
        self._ros_started_at = time.monotonic()
        self._ros_last_receive = None
        self._ros_error = None

        worker = BenchRosReceiver()
        self._ros_receiver = worker

        worker.sample_ready.connect(self._on_ros_sample)
        worker.status_changed.connect(self._on_ros_status)
        worker.error_occurred.connect(self._on_ros_error)
        worker.finished.connect(self._on_ros_finished)

        self.start_button.setEnabled(False)
        self.ros_start_button.setEnabled(False)
        self.ros_stop_button.setEnabled(True)
        self.ws_start_button.setEnabled(False)

        self.status_label.setText(
            "ROS 2受信待機中｜/bench/events"
        )
        self._ros_watchdog.start()
        worker.start()

    def stop_ros(self):
        worker = self._ros_receiver
        if worker is None:
            return

        worker.requestInterruption()
        self.ros_stop_button.setEnabled(False)
        self.status_label.setText("ROS 2受信の停止処理中")

    def _on_ros_sample(self, record):
        worker = self._ros_receiver
        if worker is None or worker.isInterruptionRequested():
            return

        try:
            if not self.push_sample(record):
                return
        except (ValueError, TypeError, KeyError) as exc:
            self.status_label.setText(
                "ROS 2受信データが不正: " + str(exc)
            )
            return

        self._ros_last_receive = time.monotonic()
        self.status_label.setText(
            "ROS 2受信中｜/bench/events｜実機未接続"
        )

    def _on_ros_status(self, message):
        worker = self._ros_receiver
        if (
            worker is not None
            and not worker.isInterruptionRequested()
            and self._ros_last_receive is None
            and self._ros_error is None
        ):
            self.status_label.setText(message)

    def _on_ros_error(self, message):
        self._ros_error = message
        self.status_label.setText(message)

    def _on_ros_finished(self):
        self._ros_watchdog.stop()
        self._ros_receiver = None

        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.ros_start_button.setEnabled(True)
        self.ros_stop_button.setEnabled(False)
        self.ws_start_button.setEnabled(True)

        self.status_label.setText(
            self._ros_error or
            "ROS 2受信停止｜最終受信値を表示"
        )

    def _update_ros_status(self):
        worker = self._ros_receiver
        if (
            worker is None
            or worker.isInterruptionRequested()
            or self._ros_error is not None
        ):
            return

        latest = (
            self._ros_last_receive
            if self._ros_last_receive is not None
            else self._ros_started_at
        )
        if latest is None:
            return

        if time.monotonic() - latest >= 2.0:
            if self._ros_last_receive is None:
                self.status_label.setText(
                    "ROS 2待機中｜2秒以上イベント未受信"
                )
            else:
                self.status_label.setText(
                    "ROS 2受信タイムアウト｜数値は最終受信値"
                )

    def clear_session(self):
        if (
            self.timer.isActive()
            or self._ros_receiver is not None
            or self._ws_receiver is not None
        ):
            self.status_label.setText(
                "受信を停止してから記録をクリアしてください"
            )
            return

        if self.samples:
            answer = QMessageBox.question(
                self,
                "記録のクリア確認",
                "画面の記録をクリアします。"
                "SQLiteの保存済みファイルは削除しません。\n"
                "現在の記録をクリアしますか？",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        if self._journal is not None:
            self._journal.close()
            self._journal = None
        self._sample_total = 0
        self._storage_error = None
        self.journal_path_label.setText(
            "自動記録：次の受信時に新規作成"
        )
        self.start_button.setEnabled(True)
        self.ros_start_button.setEnabled(True)
        self.ws_start_button.setEnabled(True)
        self.samples.clear()
        self.plot.set_samples([])
        self.demo_time = 0.0
        self._session_mode = None
        self._ros_last_receive = None

        for label in (
            self.altitude_label,
            self.accel_label,
            self.pressure_label,
            self.phase_label,
        ):
            label.setText("—")

        self.count_label.setText("0")
        self.source_label.setText("データ元：未取得")
        self.status_label.setText("停止中｜記録なし")

    def start_demo(self):
        if self._storage_error is not None:
            self.status_label.setText(
                "記録エラー：記録を確認し、停止後にクリアしてください"
            )
            return
        if (
            self.timer.isActive()
            or self._ros_receiver is not None
            or self._ws_receiver is not None
        ):
            return

        if self.samples and self._session_mode != "demo":
            self.status_label.setText(
                "別の記録があります。CSV保存後、記録クリアしてください。"
            )
            return

        self._session_mode = "demo"
        self.ros_start_button.setEnabled(False)
        self.ws_start_button.setEnabled(False)
        self.status_label.setText(
            "模擬データ生成中｜実機未接続"
        )
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.timer.start()

    def _tick_demo(self):
        self.demo_time += 0.2
        t = self.demo_time

        altitude = max(0.0, 30.0 - t * 0.9)
        phase = (
            "降下中（模擬）"
            if altitude > 0
            else "着地（模擬）"
        )

        self.push_sample({
            "time_s": round(t, 3),
            "altitude_m": altitude,
            "accel_mps2": 9.81 + 0.7 * math.sin(t * 2),
            "pressure_pa": 101325.0 - altitude * 11.8,
            "phase": phase,
            "source": "demo",
        })

    def stop_demo(self):
        self.timer.stop()
        self.ros_start_button.setEnabled(True)
        self.ws_start_button.setEnabled(True)
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.status_label.setText(
            "停止中｜最後の模擬データを表示"
        )

    def export_csv(self, path):
        if self._journal is None or self._sample_total == 0:
            raise ValueError("保存するデータがありません")
        self._journal.export_csv(path)

    def save_csv(self):
        if not self.samples:
            QMessageBox.information(
                self, "CSV保存",
                "まず模擬データを生成してください。"
            )
            return

        path, _ = QFileDialog.getSaveFileName(
            self,
            "CSV保存先を選択",
            "cansat-telemetry-demo.csv",
            "CSVファイル (*.csv)",
        )

        if not path:
            return

        try:
            self.export_csv(path)
        except Exception as exc:
            QMessageBox.warning(
                self, "CSV保存に失敗",
                f"保存できませんでした。\n{exc}"
            )
            return

        QMessageBox.information(
            self, "CSV保存",
            "CSVを保存しました。"
        )

    def closeEvent(self, event):
        self.timer.stop()

        worker = self._ros_receiver
        if worker is not None and worker.isRunning():
            worker.requestInterruption()
            if not worker.wait(3000):
                self.status_label.setText(
                    "ROS 2停止処理中です。終了後に閉じてください。"
                )
                event.ignore()
                return

        self._ws_watchdog.stop()
        if self._ws_receiver is not None:
            self._ws_receiver.close()
            self._ws_receiver = None
        self._ros_watchdog.stop()
        if self._journal is not None:
            try:
                self._journal.close()
            except sqlite3.Error as exc:
                self.status_label.setText(
                    "SQLite終了エラー：" + str(exc)
                )
                event.ignore()
                return
            self._journal = None
        super().closeEvent(event)
