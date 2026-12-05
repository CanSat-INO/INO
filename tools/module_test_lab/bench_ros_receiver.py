"""Read-only ROS 2 receiver for local CanSat-lab telemetry."""

import json

from PySide6.QtCore import QThread, Signal

from bench_telemetry_adapter import normalize_bench_event


class BenchRosReceiver(QThread):
    """Subscribe to bench events without blocking the Qt GUI."""

    sample_ready = Signal(dict)
    status_changed = Signal(str)
    error_occurred = Signal(str)

    TOPIC = "/bench/events"
    MAX_JSON_CHARS = 1_000_000

    def accept_json(self, raw):
        """Validate and normalize one event; no ROS needed for tests."""
        if not isinstance(raw, str):
            return False

        if len(raw) > self.MAX_JSON_CHARS:
            return False

        try:
            event = json.loads(raw)
            record = normalize_bench_event(event)
        except (ValueError, TypeError, OverflowError):
            return False

        if record is None:
            return False

        self.sample_ready.emit(record)
        return True

    def _on_message(self, message):
        """Called by rclpy from the receiver thread."""
        self.accept_json(getattr(message, "data", None))

    def run(self):
        """Create a private ROS context and subscribe until stopped."""
        context = None
        node = None
        executor = None

        try:
            import rclpy
            from rclpy.context import Context
            from rclpy.node import Node
            from rclpy.executors import SingleThreadedExecutor
            from std_msgs.msg import String

            context = Context()
            rclpy.init(context=context)

            node = Node(
                "cansat_lab_telemetry_monitor",
                context=context,
            )

            node.create_subscription(
                String,
                self.TOPIC,
                self._on_message,
                20,
            )
            executor = SingleThreadedExecutor(context=context)
            executor.add_node(node)

            self.status_changed.emit(
                "ROS 2受信待機中｜/bench/events"
            )

            while (
                not self.isInterruptionRequested()
                and context.ok()
            ):
                executor.spin_once(timeout_sec=0.2)

        except Exception as exc:
            self.error_occurred.emit(
                "ROS 2受信エラー: "
                + type(exc).__name__
                + ": "
                + str(exc)
            )

        finally:
            if executor is not None:
                try:
                    if node is not None:
                        executor.remove_node(node)
                    executor.shutdown(timeout_sec=1.0)
                except Exception:
                    pass

            if node is not None:
                try:
                    node.destroy_node()
                except Exception:
                    pass

            if context is not None:
                try:
                    if context.ok():
                        context.shutdown()
                except Exception:
                    pass

            self.status_changed.emit("ROS 2受信停止")
