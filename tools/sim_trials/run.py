#!/usr/bin/env python3
"""Run an isolated numerical SDK Main trial and export its evidence."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "ros2_ws/src/ino_mission_sim/tools"))

import numpy as np

from mission_config import load_mission
from model import Crane, NumericalFlight, Plane
from sensor_faults import SensorBank

MODEL_VERSION = "ino-crane-numerical-v1"
STATES = ("BOOT", "STANDBY", "DESCENT", "LANDING_CHECK", "SEPARATION", "DEPLOYMENT",
          "NAV_INIT", "DRIVING", "OBSERVATION", "NAV_UPDATE", "FINISHED", "RECOVERING", "SAFE_STOP")
EVENTS = ("descent_detected", "landing_candidate", "landing_confirmed")
CHANNELS = ("imu", "gnss", "barometer")
CASES = ("crane", "sway", "opening", "low", "wind", "ring", "sensor-faults",
         "no-release", "no-contact")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def scenario(value):
    cfg = read_json(HERE / "scenarios/crane.json")
    if value not in CASES:
        return read_json(value)
    if value == "sway":
        cfg["release"]["sway_m"] = .7
    elif value == "opening":
        cfg["descent"] = {"parachute": {"opening_s": .08}}
    elif value == "low":
        cfg["release"]["height_m"] = 12.
    elif value == "wind":
        cfg["descent"] = {"wind": {"mean_enu_mps": [7.5, 1., 0.], "turbulence_std_mps": .6}}
    elif value == "ring":
        cfg["contact"].update(ring_m=.035, settle_s=3., restitution=.35)
    elif value == "sensor-faults":
        cfg["faults"] = {
            "gnss": {"blackouts": [[2., 7.]], "delay_s": .4},
            "imu": {"noise_std": .12, "drop_probability": .15, "delay_s": .03,
                    "blackouts": [[5., 6.]]},
            "barometer": {"bias": 80., "delay_s": .2, "blackouts": [[6., 9.]]},
        }
    elif value == "no-release":
        cfg["release"]["time_s"] = None
    elif value == "no-contact":
        cfg["contact"]["enabled"] = False
    return cfg


def update_nested(target, values):
    for key, value in values.items():
        if key not in target:
            raise ValueError(f"Unknown descent setting: {key}")
        if isinstance(value, dict):
            update_nested(target[key], value)
        else:
            target[key] = value


def prepare(cfg, seed):
    profile = read_json(HERE / "profiles/ino.json")
    if cfg["profile"] != profile["id"] or cfg["backend"] != "numerical":
        raise ValueError("Only the INØ numerical profile is available")
    if cfg["field"]["kind"] != "plane" or cfg["release"]["kind"] != "crane":
        raise ValueError("Initial backend supports flat ground and crane release")
    release = Crane(**{k: v for k, v in cfg["release"].items() if k != "kind"})
    field = Plane(cfg["field"]["ground_z_m"])
    duration, period = cfg["duration_s"], cfg["control_period_ms"]
    if (not math.isfinite(duration) or not 0 < duration <= 120 or type(period) is not int
            or not 5 <= period <= 100 or duration * 1000 < period):
        raise ValueError("Duration must contain at least one 5–100 ms tick, up to 120 s")
    if (not all(map(math.isfinite, (field.z_m, release.height_m, release.sway_m, release.sway_hz)))
            or not field.z_m < release.height_m or release.sway_m < 0 or release.sway_hz < 0
            or (release.time_s is not None and not 0 < release.time_s < duration)):
        raise ValueError("Invalid crane geometry or release time")
    contact = cfg["contact"]
    if (type(contact["enabled"]) is not bool or not 0 <= contact["restitution"] <= 1
            or not 0 < contact["settle_s"] <= 15 or not 0 <= contact["ring_m"] <= 1):
        raise ValueError("Invalid contact approximation settings")
    if (set(cfg["states"]) != set(EVENTS) or
            any(state not in STATES for state in cfg["states"].values()) or
            len(set(cfg["states"].values())) != len(EVENTS)):
        raise ValueError("Supply distinct valid Main states for the three events")
    if not set(cfg["faults"]) <= set(CHANNELS):
        raise ValueError("Only IMU, GNSS and barometer faults are supported")
    model_config = load_mission(ROOT / profile["descent_config"])
    model_config["release_height_m"] = release.height_m - field.z_m
    update_nested(model_config["descent"], cfg.get("descent", {}))
    model_config["descent"]["wind"]["seed"] = seed
    if model_config["descent"]["parachute"]["trigger"] == "command":
        raise ValueError("The numerical backend supports time or altitude opening")
    return profile, model_config, NumericalFlight(model_config, release, field, contact)


def sample_values(flight, profile, yaw):
    x, y, z = flight.position
    lat, lon, alt = profile["gnss_origin"]
    # Local tangent-plane approximation around the declared WGS84 origin.
    gnss = [lat + y / 111320., lon + x / (111320. * math.cos(math.radians(lat))), alt + z]
    pressure = profile["sea_level_pressure_pa"] * (1 - 2.25577e-5 * gnss[2])**5.25588
    return {"imu": flight.imu(yaw), "gnss": gnss, "barometer": [pressure]}


def tick_rows(cfg, seed, flight, profile, model_config):
    bank = SensorBank(cfg["faults"], seed)
    period_ns = cfg["control_period_ms"] * 1_000_000
    yaw = math.radians(model_config["release_yaw_deg"])
    delivery = {}
    limits = np.array([profile["imu_accel_range_mps2"]] * 3 + [profile["imu_gyro_range_radps"]] * 3)
    duration_ns = round(cfg["duration_s"] * 1e9)
    last_acquisition = -1_000_000
    for now in range(0, duration_ns + 1, period_ns):
        while last_acquisition < now:
            last_acquisition += 1_000_000
            acquired = last_acquisition / 1e9
            flight.advance(acquired)
            for name, values in sample_values(flight, profile, yaw).items():
                bank.channels[name].push(acquired, values)
        t = now / 1e9
        samples = bank.read(t)
        row = {"time_ns": now}
        wire = [now, period_ns / 1e9]
        for name, width in zip(CHANNELS, (6, 3, 1)):
            sample = samples[name]
            present = sample["stamp_s"] is not None
            serial = sample["serial"]
            if present and delivery.get(name, (None,))[0] != serial:
                delivery[name] = (serial, now)
            stamp = round(sample["stamp_s"] * 1e9) if present else 0
            received = delivery[name][1] if present else 0
            values = np.array(sample["value"]) if present else np.zeros(width)
            if not np.isfinite(values).all() or values.shape != (width,):
                raise ValueError(f"Invalid numerical sensor shape or value: {name}")
            saturated = name == "imu" and bool((np.abs(values) > limits).any())
            if name == "imu":
                values = np.clip(values, -limits, limits)
            valid = sample["valid"]
            if name == "gnss":
                valid = valid and abs(values[0]) <= 90 and abs(values[1]) <= 180
            if name == "barometer":
                valid = valid and values[0] > 0
            wire.extend((int(present), int(valid), stamp, received, serial, *values))
            state = ("missing" if not present else "stale" if not sample["valid"]
                     else "invalid" if not valid else "valid")
            row.update({f"{name}_sample_state": state, f"{name}_valid": bool(valid), f"{name}_stamp_ns": stamp if present else None,
                        f"{name}_received_ns": received if present else None, f"{name}_seq": serial,
                        f"{name}_saturated": saturated})
            units = {"imu": ("fx_mps2", "fy_mps2", "fz_mps2", "gx_radps", "gy_radps", "gz_radps"),
                     "gnss": ("latitude_deg", "longitude_deg", "altitude_m"),
                     "barometer": ("pressure_pa",)}
            for key, value in zip(units[name], values):
                row[f"{name}_{key}"] = float(value) if present else None
                # IMU components are optional; GNSS/barometer are plain fields.
                row[f"sdk_{name}_{key}"] = None if name == "imu" and not valid else float(value)
        yield row, " ".join(map(str, wire))


def controller_build(controller, folder):
    types = {"sdk": ("participant_sdk", ROOT / "cansat/development/include/MainScaffold.h"),
             "reference": ("reference_mission", HERE / "controllers/reference.hpp"),
             "example": ("connection_example", HERE / "controllers/example.hpp")}
    kind, path = types.get(controller, ("participant_sdk", Path(controller).resolve()))
    if not path.is_file() or path.suffix not in (".h", ".hpp"):
        raise ValueError("Controller must be sdk, reference, example, or a trusted C++ header")
    binary = folder / "controller"
    flags = [f"-DINO_TRIAL_CONTROLLER_HEADER={json.dumps(str(path), ensure_ascii=False)}"]
    subprocess.run(["g++", "-std=c++17", "-O2", *flags,
                    "-I", str(ROOT / "cansat/development/include"),
                    "-I", str(ROOT / "interfaces/include"),
                    str(HERE / "controllers/entry.cpp"), "-o", str(binary)], check=True, timeout=60)
    return binary, {"kind": kind, "header": str(path), "header_sha256": hash_file(path),
                    "binary_sha256": hash_file(binary)}


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect_replies(output, rows, event_states):
    responses = output.splitlines()
    if len(responses) != len(rows):
        raise ValueError("Controller returned an unexpected number of ticks")
    times = {event: [] for event in EVENTS}
    events, requests = [], []
    previous = None
    for row, line in zip(rows, responses):
        state_id, deploy, drive, diagnostic = map(int, line.split())
        if not 0 <= state_id < len(STATES) or deploy not in (0, 1) or drive not in (0, 1):
            raise ValueError("Invalid controller response")
        t = row["time_ns"] / 1e9
        state = STATES[state_id]
        transition = state != previous
        if transition:
            for event, mapped in event_states.items():
                if mapped == state:
                    times[event].append(t)
        if deploy or drive:
            requests.append({"time_s": t, "deploy": bool(deploy), "drive": bool(drive)})
        events.append({"time_s": t, "state": state, "transition": transition,
                       "deploy_requested": bool(deploy), "drive_requested": bool(drive),
                       "diagnostic_code": diagnostic})
        previous = state
    return times, events, requests


def evaluate(times, truth, requests):
    metrics = {}
    for index, event in enumerate(EVENTS):
        actual = truth["release_s" if index == 0 else "contact_s"]
        detections = times[event]
        after = [t for t in detections if actual is not None and t >= actual]
        early = [t for t in detections if actual is not None and t < actual]
        false = detections if actual is None else early if event != "landing_candidate" else []
        metrics[event] = {"times_s": detections, "first_s": next(iter(detections), None),
                          "early_s": early, "false_positive_s": false,
                          "missed": actual is not None and not after,
                          "delay_s": after[0] - actual if after else None}
    for request in requests:
        t = request["time_s"]
        request["before_release"] = truth["release_s"] is None or t < truth["release_s"]
        request["before_contact"] = truth["contact_s"] is None or t < truth["contact_s"]
        request["before_rest"] = truth["rest_s"] is None or t < truth["rest_s"]
        request["executed"] = False
    return metrics


def csv_file(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", default="crane", help="built-in scenario or JSON path")
    parser.add_argument("--controller", required=True, help="sdk, reference, example, or trusted C++ header")
    parser.add_argument("--seed", type=int, default=27)
    parser.add_argument("--out", type=Path, required=True, help="new results directory")
    args = parser.parse_args()
    if not 0 <= args.seed < 2**64:
        parser.error("Seed must be an unsigned 64-bit integer")
    try:
        cfg = scenario(args.scenario)
        profile, model_config, flight = prepare(cfg, args.seed)
        with tempfile.TemporaryDirectory(prefix="ino-numerical-") as temp:
            binary, controller = controller_build(args.controller, Path(temp))
            host_started_at = datetime.now(timezone.utc).isoformat()
            start = time.perf_counter()
            rows, wires = zip(*tick_rows(cfg, args.seed, flight, profile, model_config))
            output = subprocess.run([str(binary)], input="\n".join(wires) + "\n",
                                    text=True, capture_output=True, check=True, timeout=30).stdout
            times, events, requests = collect_replies(output, rows, cfg["states"])
            host_elapsed = time.perf_counter() - start
        truth = {"release_s": flight.released_at, "contact_s": flight.contact_at,
                 "rest_s": flight.rest_at if flight.rest_at is not None and
                 flight.rest_at <= flight.time_s else None,
                 "parachute_trigger_s": (flight.released_at + flight.flight.triggered_at
                                           if flight.flight.triggered_at is not None else None),
                 "precontact_down_mps": flight.impact_speed if flight.contact_at is not None else None}
        metrics = evaluate(times, truth, requests)
        deterministic = json.dumps([rows, events, truth], sort_keys=True, allow_nan=False).encode()
        result = {"model_version": MODEL_VERSION, "seed": args.seed, "scenario": cfg,
                  "profile": profile, "effective_descent": model_config["descent"],
                  "effective_model": model_config, "controller": controller,
                  "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                  "dirty": bool(subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT)),
                  "control_period_ms": cfg["control_period_ms"], "ticks": len(rows),
                  "simulated_duration_s": flight.time_s, "host_elapsed_s": host_elapsed, "host_started_utc": host_started_at,
                  "trace_sha256": hashlib.sha256(deterministic).hexdigest(),
                  "evaluation": metrics, "requests": requests,
                  "unsafe_requests": sum(request["before_rest"] for request in requests),
                  "outputs_enabled": False, "acceptance": "not_scored"}
        args.out.mkdir(parents=True, exist_ok=False)
        csv_file(args.out / "sensors.csv", rows)
        csv_file(args.out / "events.csv", events)
        for name, data in (("ground_truth.json", truth), ("result.json", result)):
            (args.out / name).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Trial failed: {error}\n")


if __name__ == "__main__":
    main()
