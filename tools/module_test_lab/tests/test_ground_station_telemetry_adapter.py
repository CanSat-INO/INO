import json
import math

from ground_station_telemetry_adapter import (
    GroundStationTelemetryAdapter,
)


BASE = 1_800_000_000_000


def packet(**changes):
    result = {
        "serverTime": BASE,
        "altitude": 30.5,
        "pressure": 1013.25,
        "baroValid": True,
        "accelX": 3.0,
        "accelY": 4.0,
        "accelZ": 0.0,
        "imuValid": True,
        "state": 3,
    }
    result.update(changes)
    return result


def test_valid_telemetry():
    sample = GroundStationTelemetryAdapter().parse(
        json.dumps(packet())
    )
    assert sample is not None
    assert sample["time_s"] == 0.0
    assert sample["altitude_m"] == 30.5
    assert sample["pressure_pa"] == 101325.0
    assert sample["accel_mps2"] == 5.0
    assert sample["phase"] == "state=3"


def test_missing_sensor_values_are_not_zero():
    sample = GroundStationTelemetryAdapter().parse(
        packet(baroValid=False, imuValid=False)
    )
    assert sample is not None
    assert sample["altitude_m"] is None
    assert sample["pressure_pa"] is None
    assert sample["accel_mps2"] is None


def test_bad_json_rejected():
    adapter = GroundStationTelemetryAdapter()
    assert adapter.parse("{broken") is None
    assert adapter.parse("[]") is None
    assert adapter.parse(b"\xff") is None


def test_nonfinite_sensor_values_not_displayed():
    sample = GroundStationTelemetryAdapter().parse(
        packet(
            altitude=float("nan"),
            pressure=float("inf"),
            accelX=float("nan"),
        )
    )
    assert sample is not None
    assert sample["altitude_m"] is None
    assert sample["pressure_pa"] is None
    assert sample["accel_mps2"] is None


def test_time_is_relative_and_out_of_order_is_rejected():
    adapter = GroundStationTelemetryAdapter()
    assert adapter.parse(packet())["time_s"] == 0.0

    later = adapter.parse(packet(serverTime=BASE + 1000))
    assert later["time_s"] == 1.0

    assert adapter.parse(packet(serverTime=BASE + 500)) is None


def test_unrelated_message_rejected():
    adapter = GroundStationTelemetryAdapter()
    assert adapter.parse({
        "serverTime": BASE,
        "type": "command",
        "action": "start",
    }) is None


def test_oversized_message_rejected():
    adapter = GroundStationTelemetryAdapter()
    assert adapter.parse("x" * 70000) is None


def test_reset_starts_new_session():
    adapter = GroundStationTelemetryAdapter()
    adapter.parse(packet())
    adapter.parse(packet(serverTime=BASE + 1000))
    adapter.reset()
    assert adapter.parse(
        packet(serverTime=BASE + 500)
    )["time_s"] == 0.0
