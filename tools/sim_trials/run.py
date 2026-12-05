#!/usr/bin/env python3
"""Run an isolated numerical SDK Main trial and export its evidence."""

import argparse
import csv
from contextlib import nullcontext
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ros2_ws/src/ino_mission_sim/tools"))

import numpy as np

from mission_config import load_mission
from model import Crane, Lift, NumericalFlight, Plane
from sensor_faults import SensorBank
from run_process import Cancelled, RunProcess
from tools.module_test_lab.trial_contract import Artifact, MANIFEST, TrialInput, TrialRun, Versions

MODEL_VERSION = "ino-crane-numerical-v2"
STATES = ("BOOT", "STANDBY", "DESCENT", "LANDING_CHECK", "SEPARATION", "DEPLOYMENT",
          "NAV_INIT", "DRIVING", "OBSERVATION", "NAV_UPDATE", "FINISHED", "RECOVERING", "SAFE_STOP")
EVENTS = ("descent_detected", "landing_candidate", "landing_confirmed")
CHANNELS = ("imu", "gnss", "barometer")
CASES = ("crane", "sway", "opening", "low", "wind", "ring", "sensor-faults",
         "no-release", "no-contact", "ascent-stop", "long-wait", "soft-landing")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def scenario(value):
    cfg = read_json(HERE / "scenarios/crane.json")
    if value not in CASES:
        return read_json(value)
    if value == "ascent-stop":
        cfg["release"]["lifts"] = [[1., 6., 12., 1., .12], [9., 18., 18., 1.5, 2.]]
    elif value == "long-wait":
        cfg["release"]["time_s"] = 50.
        cfg["duration_s"] = 65.
    elif value == "soft-landing":
        cfg["release"]["height_m"] = 14.
        cfg["release"]["lifts"][0][2] = 14.
        cfg["descent"] = {"parachute": {"trigger_time_s": .1, "opening_s": .3}}
        cfg["contact"]["impact_pulse_s"] = .14
    elif value == "sway":
        cfg["release"]["sway_m"] = .7
    elif value == "opening":
        cfg["descent"] = {"parachute": {"opening_s": .08}}
    elif value == "low":
        cfg["release"]["height_m"] = 12.
        cfg["release"]["lifts"][0][2] = 12.
    elif value == "wind":
        cfg["descent"] = {"wind": {"mean_enu_mps": [7.5, 1., 0.], "turbulence_std_mps": .6}}
    elif value == "ring":
        cfg["contact"].update(ring_m=.035, settle_s=3., restitution=.35)
    elif value == "sensor-faults":
        cfg["faults"] = {
            "gnss": {"blackouts": [[19., 24.]], "delay_s": .4},
            "imu": {"noise_std": .12, "drop_probability": .15, "delay_s": .03,
                    "blackouts": [[21., 22.]]},
            "barometer": {"bias": 80., "delay_s": .2, "blackouts": [[23., 26.]]},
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


def crane_release(spec, ground_z_m, duration):
    lifts = tuple(Lift(*entry) for entry in spec.get("lifts", []))
    release = Crane(spec["time_s"], spec["height_m"], spec["sway_m"], spec["sway_hz"], ground_z_m, lifts)
    if (not all(map(math.isfinite, (ground_z_m, release.height_m, release.sway_m, release.sway_hz)))
            or not ground_z_m < release.height_m or release.sway_m < 0 or release.sway_hz < 0
            or (release.time_s is not None and not 0 < release.time_s < duration)):
        raise ValueError("Invalid crane geometry or release time")
    lift_end = 0.
    for lift in lifts:
        if (not all(map(math.isfinite, vars(lift).values())) or not lift_end <= lift.start_s < lift.end_s
                or lift.end_s > (release.time_s if release.time_s is not None else duration)
                or lift.height_m <= 0 or min(lift.ramp_up_s, lift.ramp_down_s) <= 0
                or lift.ramp_up_s + lift.ramp_down_s > lift.end_s - lift.start_s):
            raise ValueError("Invalid crane lift segment")
        lift_end = lift.end_s
    if lifts and not math.isclose(sum(lift.height_m for lift in lifts), release.height_m - ground_z_m):
        raise ValueError("Crane lift increments must reach release height")
    return release


RELEASE_MODELS = {"crane": crane_release}


def prepare(cfg, seed):
    profile = read_json(HERE / "profiles/ino.json")
    if cfg["profile"] != profile["id"] or cfg["backend"] != "numerical":
        raise ValueError("Only the INØ numerical profile is available")
    if cfg["field"]["kind"] != "plane":
        raise ValueError("The numerical backend currently requires flat ground")
    field = Plane(cfg["field"]["ground_z_m"])
    spec = cfg["release"]
    release_factory = RELEASE_MODELS.get(spec["kind"])
    if release_factory is None:
        raise ValueError(f"Unsupported release mode: {spec['kind']}")
    duration, period = cfg["duration_s"], cfg["control_period_ms"]
    if (not math.isfinite(duration) or not 0 < duration <= 120 or type(period) is not int
            or not 5 <= period <= 100 or duration * 1000 < period):
        raise ValueError("Duration must contain at least one 5–100 ms tick, up to 120 s")
    release = release_factory(spec, field.z_m, duration)
    contact = cfg["contact"]
    if (type(contact["enabled"]) is not bool or not 0 <= contact["restitution"] <= 1
            or not 0 < contact.get("impact_pulse_s", .035) <= contact["settle_s"]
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


def tick_rows(cfg, seed, flight, profile, model_config, truth_rows=None, check_cancel=None):
    bank = SensorBank(cfg["faults"], seed)
    period_ns = cfg["control_period_ms"] * 1_000_000
    yaw = math.radians(model_config["release_yaw_deg"])
    channels = {name: bank.channels[name] for name in CHANNELS}
    delivery = {}
    limits = np.array([profile["imu_accel_range_mps2"]] * 3 + [profile["imu_gyro_range_radps"]] * 3)
    duration_ns = round(cfg["duration_s"] * 1e9)
    last_acquisition = -1_000_000
    for now in range(0, duration_ns + 1, period_ns):
        if check_cancel is not None:
            check_cancel()
        while last_acquisition < now:
            last_acquisition += 1_000_000
            acquired = last_acquisition / 1e9
            flight.advance(acquired)
            # Match Channel.push's timing tolerance and only synthesize an acquisition when due.
            if any(acquired + 1e-9 >= channel.next for channel in channels.values()):
                for name, values in sample_values(flight, profile, yaw).items():
                    channels[name].push(acquired, values)
        t = now / 1e9
        samples = bank.read(t)
        if truth_rows is not None:
            truth_rows.append({"time_ns": now, "phase": flight.phase(),
                               "altitude_m": float(flight.position[2]),
                               "vertical_mps": float(flight.velocity[2]),
                               "vertical_accel_mps2": float(flight.acceleration[2])})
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


def controller_build(controller, folder, process=None, build_log=None):
    types = {"sdk": ("participant_sdk", ROOT / "cansat/development/include/MainScaffold.h"),
             "reference": ("evaluator_test_double", HERE / "controllers/test_double.hpp"),
             "test-double": ("evaluator_test_double", HERE / "controllers/test_double.hpp"),
             "reference-mission": ("reference_mission", HERE / "controllers/reference.hpp"),
             "example": ("connection_example", HERE / "controllers/example.hpp")}
    kind, path = types.get(controller, ("participant_sdk", Path(controller).resolve()))
    if not path.is_file() or path.suffix not in (".h", ".hpp"):
        raise ValueError("Controller must be sdk, test-double, reference-mission, example, or a trusted C++ header")
    binary = folder / "controller"
    flags = [f"-DINO_TRIAL_CONTROLLER_HEADER={json.dumps(str(path), ensure_ascii=False)}"]
    sdk_source = ROOT / "cansat/development/src/MainScaffold.cpp"
    sources = [sdk_source] if controller == "sdk" or path == (ROOT / "cansat/development/include/MainScaffold.h").resolve() else []
    command = ["g++", "-std=c++17", "-O2", *flags,
               "-I", str(ROOT / "cansat/development/include"),
               "-I", str(ROOT / "interfaces/include"),
               str(HERE / "controllers/entry.cpp"),
               *[str(source) for source in sources],
               "-o", str(binary)]
    process = process or RunProcess()
    logfile = build_log.open("w", encoding="utf-8") if build_log else nullcontext(None)
    with logfile as log:
        version = process.run(["g++", "--version"], stdout=subprocess.PIPE, stderr=log,
                              text=True, timeout=10)
        if log is not None:
            log.write(version)
            log.flush()
        process.run(command, stdout=log, stderr=subprocess.STDOUT if log else None, timeout=60)
    return binary, {"kind": kind, "header": str(path), "header_sha256": hash_file(path),
                    "sources": [{"path": str(source), "sha256": hash_file(source)} for source in sources],
                    "binary_sha256": hash_file(binary), "worker_protocol": 2,
                    "build_commit": git_value("rev-parse", "HEAD"),
                    "build_dirty": bool(git_value("status", "--porcelain", "--untracked-files=no")),
                    "compiler": version.splitlines()[0]}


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


def git_value(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def obtain_worker(args, folder, process):
    if args.worker:
        binary = args.worker.resolve()
        controller = read_json(binary.with_name(binary.name + ".json"))
        if controller["worker_protocol"] != 2 or controller["binary_sha256"] != hash_file(binary):
            raise ValueError("Worker metadata, binary hash or protocol mismatch")
        return binary, controller
    destination = None
    if args.save_worker:
        destination = args.save_worker.parent.resolve() / args.save_worker.name
        manifest = destination.with_name(destination.name + ".json")
        if destination.exists() or manifest.exists() or destination.is_symlink() or manifest.is_symlink():
            raise ValueError("Worker or manifest already exists")
        if not destination.parent.is_dir():
            raise ValueError("Saved worker directory does not exist")
    binary, controller = controller_build(args.controller, folder, process, args.out / "build.log")
    if destination is not None:
        process.check()
        created = []
        try:
            with destination.open("xb") as target:
                created.append(destination)
                with binary.open("rb") as source:
                    shutil.copyfileobj(source, target)
            shutil.copymode(binary, destination)
            with manifest.open("x", encoding="utf-8") as stream:
                created.append(manifest)
                json.dump(controller, stream, indent=2, allow_nan=False)
                stream.write("\n")
        except BaseException:
            for path in created:
                path.unlink(missing_ok=True)
            raise
    return binary, controller


def execute(cfg, seed, binary, controller, out, provenance, plot, process):
    profile, model_config, flight = prepare(cfg, seed)
    out.mkdir(parents=True, exist_ok=False)
    host_started_at = datetime.now(timezone.utc).isoformat()
    start = time.perf_counter()
    truth_rows = []
    rows, wires = zip(*tick_rows(cfg, seed, flight, profile, model_config, truth_rows, process.check))
    with tempfile.TemporaryDirectory(prefix="ino-trial-response-") as response_dir:
        response = Path(response_dir) / "ticks"
        with (out / "controller.stdout.log").open("w") as stdout, (out / "controller.stderr.log").open("w") as stderr:
            process.run_with_input([str(binary), "--response", str(response)], input="\n".join(wires) + "\n",
                        text=True, stdout=stdout, stderr=stderr, timeout=30)
        times, events, requests = collect_replies(response.read_text(encoding="utf-8"), rows, cfg["states"])
    host_elapsed = time.perf_counter() - start

    truth = {"release_s": flight.released_at, "contact_s": flight.contact_at,
             "rest_s": flight.rest_at if flight.rest_at is not None and flight.rest_at <= flight.time_s else None,
             "parachute_trigger_s": (flight.released_at + flight.flight.triggered_at
                                     if flight.flight.triggered_at is not None else None),
             "precontact_down_mps": flight.impact_speed if flight.contact_at is not None else None}
    metrics = evaluate(times, truth, requests)
    deterministic = json.dumps([rows, events, truth, truth_rows], sort_keys=True, allow_nan=False).encode()
    result = {"model_version": MODEL_VERSION, "seed": seed, "scenario": cfg,
              "profile": profile, "effective_descent": model_config["descent"],
              "effective_model": model_config, "controller": controller, **provenance,
              "control_period_ms": cfg["control_period_ms"], "ticks": len(rows),
              "simulated_duration_s": flight.time_s, "host_elapsed_s": host_elapsed, "host_started_utc": host_started_at,
              "trace_sha256": hashlib.sha256(deterministic).hexdigest(),
              "evaluation": metrics, "requests": requests,
              "unsafe_requests": sum(request["before_rest"] for request in requests),
              "outputs_enabled": False, "acceptance": "not_scored"}
    csv_file(out / "sensors.csv", rows)
    csv_file(out / "events.csv", events)
    csv_file(out / "ground_truth.csv", truth_rows)
    write_json(out / "ground_truth.json", truth)
    write_json(out / "result.json", result)
    if plot:
        from plot_trial import render
        render(out)
    return result, truth


def aggregate(trials):
    summary = {}
    for index, event in enumerate(EVENTS):
        entries = [result["evaluation"][event] for result, _ in trials]
        truth_key = "release_s" if index == 0 else "contact_s"
        eligible = sum(truth[truth_key] is not None for _, truth in trials)
        delays = sorted(entry["delay_s"] for entry in entries if entry["delay_s"] is not None)
        misses = sum(entry["missed"] for entry in entries)
        false = sum(bool(entry["false_positive_s"]) for entry in entries)
        summary[event] = {
            "trials": len(trials), "truth_present_trials": eligible,
            "detected_trials": len(delays), "missed_trials": misses,
            "early_trials": sum(bool(entry["early_s"]) for entry in entries),
            "false_positive_trials": false,
            "detection_rate": len(delays) / eligible if eligible else None,
            "miss_rate": misses / eligible if eligible else None,
            "false_positive_trial_rate": false / len(trials),
            "delay_median_s": statistics.median(delays) if delays else None,
            "delay_p95_s": delays[math.ceil(.95 * len(delays)) - 1] if delays else None,
        }
    return summary


def preflight(inputs, process):
    configs = {}
    resolved = []
    for item in inputs:
        process.check()
        try:
            if item.scenario not in configs:
                configs[item.scenario] = scenario(item.scenario)
            cfg = configs[item.scenario]
            prepare(cfg, item.seed)
            SensorBank(cfg["faults"], item.seed)
            for name, width in zip(CHANNELS, (6, 3, 1)):
                for setting in ("noise_std", "bias"):
                    values = np.asarray(cfg["faults"].get(name, {}).get(setting, 0.))
                    if values.shape not in ((), (1,), (width,)):
                        raise ValueError(f"{name} {setting} must be scalar or have {width} elements")
            resolved.append(replace(item, settings=cfg))
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as error:
            raise ValueError(f"{item.scenario}, seed {item.seed}: {error}") from error
    return tuple(resolved), configs


def atomic_write(path, write):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".snapshot-", delete=False) as tmp:
        scratch = Path(tmp.name)
    try:
        write(scratch)
        os.replace(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)


def publish(run, out, notify):
    line = run.to_json()
    atomic_write(out / MANIFEST, lambda path: path.write_text(line, encoding="utf-8"))
    if notify:
        try:
            print(line, end="", flush=True)
        except BrokenPipeError as error:
            raise Cancelled("progress consumer disconnected") from error


def batch_summary(out, controller, provenance, trials, index, groups):
    summary = {"controller": controller, **provenance, "model_version": MODEL_VERSION,
               "acceptance": "not_scored", "evaluation": aggregate(trials),
               "by_scenario": [{"scenario": value, "evaluation": aggregate(group)}
                               for value, group in groups if group], "trials": index}
    atomic_write(out / "summary.json", lambda path: write_json(path, summary))
    atomic_write(out / "trials.csv", lambda path: csv_file(path, index))


def completed_artifacts(folder, out):
    kinds = {"result.json": "trial-result", "ground_truth.json": "ground-truth",
             "ground_truth.csv": "ground-truth", "sensors.csv": "sensor-data",
             "events.csv": "events", "timeseries.png": "plot",
             "controller.stdout.log": "log", "controller.stderr.log": "log"}
    return tuple(Artifact(kind, (folder / name).relative_to(out).as_posix())
                 for name, kind in kinds.items() if (folder / name).is_file())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", action="append", help="built-in scenario or JSON path (repeatable)")
    parser.add_argument("--list-scenarios", action="store_true", help="print built-in scenario names as JSON")
    worker = parser.add_mutually_exclusive_group()
    worker.add_argument("--controller", help="sdk, test-double, reference-mission, example, or trusted C++ header")
    worker.add_argument("--worker", type=Path, help="trusted saved worker with adjacent JSON manifest")
    parser.add_argument("--save-worker", type=Path, help="save the compiled worker and manifest for future runs")
    parser.add_argument("--seed", action="append", type=int, help="unsigned 64-bit seed (repeatable)")
    parser.add_argument("--out", type=Path, help="new results directory")
    parser.add_argument("--plot", action="store_true", help="render a PNG per run (requires matplotlib)")
    parser.add_argument("--project-id", help="project ID captured by caller at startup")
    parser.add_argument("--progress-jsonl", action="store_true", help="print run snapshots to stdout as JSON Lines")
    parser.add_argument("--cancel-file", type=Path, help="cancel when this caller-owned file appears")
    args = parser.parse_args()
    if args.list_scenarios:
        print(json.dumps(CASES))
        return
    if args.out is None or (args.controller is None and args.worker is None):
        parser.error("--out and either --controller or --worker are required")
    scenarios, seeds = args.scenario or ["crane"], args.seed or [27]
    if any(not 0 <= seed < 2**64 for seed in seeds):
        parser.error("Seed must be an unsigned 64-bit integer")
    if args.worker and args.save_worker:
        parser.error("--save-worker requires --controller")
    controller_ref = args.controller if args.worker is None else str(args.worker.resolve())
    try:
        inputs = tuple(TrialInput("ino", "crane", "plane", "numerical", controller_ref, name, seed)
                       for name in scenarios for seed in seeds)
        run = TrialRun(uuid4().hex, args.project_id, inputs)
        args.out.mkdir(parents=True, exist_ok=False)
    except (OSError, ValueError) as error:
        parser.exit(2, f"Trial failed: {error}\n")
    process = RunProcess(args.cancel_file)
    old_handlers = {signum: signal.signal(signum, process.request_cancel)
                    for signum in (signal.SIGINT, signal.SIGTERM)}
    stage = args.out / ".incomplete-trial"
    try:
        publish(run, args.out, args.progress_jsonl)
        if args.plot:
            import plot_trial  # Fail before starting a batch if plotting is unavailable.
        resolved, configs = preflight(inputs, process)
        provenance = {"commit": git_value("rev-parse", "HEAD"),
                      "dirty": bool(git_value("status", "--porcelain", "--untracked-files=no"))}
        run = replace(run, inputs=resolved, versions=Versions(code=provenance["commit"], model=MODEL_VERSION))
        publish(run, args.out, False)
        with tempfile.TemporaryDirectory(prefix="ino-numerical-") as temp:
            binary, controller = obtain_worker(args, Path(temp), process)
            artifacts = (Artifact("log", "build.log"),) if (args.out / "build.log").is_file() else ()
            run = run.update("running", artifacts=artifacts,
                             versions=replace(run.versions, controller=controller["binary_sha256"]))
            publish(run, args.out, args.progress_jsonl)
            trials, index, groups = [], [], []
            batch = len(inputs) > 1
            for item in resolved:
                process.check()
                if len(trials) % len(seeds) == 0:
                    groups.append((item.scenario, []))
                trial = execute(configs[item.scenario], item.seed, binary, controller, stage,
                                provenance, args.plot, process)
                process.check()
                path = f"trial-{len(trials) + 1:04d}"
                if batch:
                    folder = args.out / path
                    stage.rename(folder)
                else:
                    folder = args.out
                    for artifact in stage.iterdir():
                        artifact.rename(folder / artifact.name)
                    stage.rmdir()
                new_artifacts = completed_artifacts(folder, args.out)
                if batch:
                    trials.append(trial)
                    groups[-1][1].append(trial)
                    result, _ = trial
                    index.append({"scenario": item.scenario, "seed": item.seed, "directory": path,
                                  "trace_sha256": result["trace_sha256"],
                                  "unsafe_requests": result["unsafe_requests"]})
                    batch_summary(args.out, controller, provenance, trials, index, groups)
                    if len(trials) == 1:
                        new_artifacts += (Artifact("summary", "summary.json"), Artifact("index", "trials.csv"))
                run = run.update("running", finished_trials=run.finished_trials + 1,
                                 artifacts=run.artifacts + new_artifacts)
                publish(run, args.out, args.progress_jsonl)
            run = run.update("completed")
            publish(run, args.out, args.progress_jsonl)
    except (Cancelled, ImportError, OSError, ValueError, TypeError, KeyError, AttributeError,
            OverflowError, subprocess.SubprocessError) as error:
        cancelled = isinstance(error, Cancelled)
        reason = " ".join(str(error).split()) or type(error).__name__
        if run.state in ("preparing", "running"):
            logs = [args.out / "build.log", stage / "controller.stdout.log", stage / "controller.stderr.log"]
            known = {artifact.path for artifact in run.artifacts}
            additional = tuple(Artifact("log", path.relative_to(args.out).as_posix())
                               for path in logs if path.is_file() and path.relative_to(args.out).as_posix() not in known)
            run = run.update("cancelled" if cancelled else "failed", reason=reason,
                             artifacts=run.artifacts + additional)
            publish(run, args.out, args.progress_jsonl and reason != "progress consumer disconnected")
        parser.exit(130 if cancelled else 2, f"Trial {'cancelled' if cancelled else 'failed'}: {reason}\n")
    finally:
        for signum, handler in old_handlers.items():
            signal.signal(signum, handler)


if __name__ == "__main__":
    main()
