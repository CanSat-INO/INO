"""Normalize local bench telemetry without ROS or GUI dependencies."""

import math


def finite_number(value):
    """Return a finite float or None."""
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def fresh(sensor, sent_ns, max_age_ns=2_000_000_000):
    """Reject expired live sensor samples; allow explicit fixtures."""
    if not isinstance(sensor, dict):
        return False

    if sensor.get("valid") is False:
        return False

    received = sensor.get("received_monotonic_ns")

    if received is None:
        return sensor.get("source") == "manual_fixture"

    if type(received) is not int or type(sent_ns) is not int:
        return False

    age = sent_ns - received
    return 0 <= age <= max_age_ns


def normalize_bench_event(event):
    """Return a telemetry record or None for unrelated events.

    Missing sensor values remain None. Never synthesize measurements.
    """
    if not isinstance(event, dict):
        return None

    if event.get("role") != "main":
        return None

    if event.get("kind") != "sensors":
        return None

    started = event.get("bench_started_ns")
    sent = event.get("bench_sent_ns")

    if type(started) is not int or type(sent) is not int:
        return None

    if started <= 0 or sent < started:
        return None

    sensors = event.get("sensors")
    if not isinstance(sensors, dict):
        return None

    altitude = None
    acceleration = None
    imu_source = "missing"
    gnss_source = "missing"

    imu = sensors.get("imu")

    if isinstance(imu, dict):
        imu_source = str(
            imu.get("source", "unknown")
        )[:40]

        if fresh(imu, sent):
            components = imu.get("acceleration_mps2")

            if isinstance(components, (list, tuple)) and len(components) == 3:
                values = [finite_number(x) for x in components]

                if all(x is not None for x in values):
                    acceleration = math.sqrt(
                        sum(x * x for x in values)
                    )

    gnss = sensors.get("gnss")

    if isinstance(gnss, dict):
        gnss_source = str(
            gnss.get("source", "unknown")
        )[:40]

        if fresh(gnss, sent) and gnss.get("valid") is True:
            value = gnss.get("value")

            if isinstance(value, dict):
                altitude = finite_number(
                    value.get("altitude_m")
                )

    deployment = event.get("deployment", "unknown")

    if not isinstance(deployment, str):
        deployment = "unknown"

    return {
        "time_s": round((sent - started) / 1e9, 3),
        "altitude_m": altitude,
        "accel_mps2": acceleration,
        "pressure_pa": None,
        "phase": "放出状態: " + deployment[:40],
        "source": (
            f"bench/imu={imu_source},gnss={gnss_source}"
        ),
    }
