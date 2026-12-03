import csv
import json
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from run import CASES, collect_replies, controller_build, evaluate, prepare, scenario, tick_rows
from tools.module_test_lab.trial_contract import TrialRun


class Trials(unittest.TestCase):
    def test_timeline_boundaries_and_sensor_faults(self):
        for name in CASES:
            with self.subTest(name=name):
                cfg = scenario(name)
                profile, model, flight = prepare(cfg, 27)
                truth = []
                rows = [row for row, _ in tick_rows(cfg, 27, flight, profile, model, truth)]
                self.assertEqual(flight.released_at, cfg["release"]["time_s"])
                if name in ("no-release", "no-contact"):
                    self.assertIsNone(flight.contact_at)
                else:
                    self.assertGreater(flight.rest_at, flight.contact_at)
                if name == "sensor-faults":
                    self.assertTrue(any(not row["gnss_valid"] and row["time_ns"] == 23_000_000_000
                                        for row in rows))
                    self.assertTrue(any(row["imu_received_ns"] > row["imu_stamp_ns"]
                                        for row in rows if row["imu_valid"]))
                else:
                    if name == "crane":
                        self.assertAlmostEqual(rows[0]["imu_fz_mps2"], 9.81)
                        # Vertical motion is approximately free fall immediately after release.
                        self.assertLess(abs(rows[1002]["imu_fz_mps2"]), 1.)
                        self.assertAlmostEqual(rows[-1]["imu_fz_mps2"], 9.81)
                if name == "crane":
                    self.assertEqual([truth[i]["phase"] for i in (0, 100, 950, 1002, -1)],
                                     ["ground_wait", "ascent", "aloft_wait", "descent_stowed", "rest"])
                elif name == "ascent-stop":
                    self.assertLess(truth[298]["vertical_accel_mps2"], -10)
                    self.assertEqual(truth[350]["phase"], "ascent_pause")
                    self.assertAlmostEqual(truth[350]["altitude_m"], 12.)
                    self.assertEqual(truth[350]["vertical_mps"], 0.)
                elif name == "long-wait":
                    self.assertEqual(truth[2300]["phase"], "aloft_wait")
                elif name == "soft-landing":
                    self.assertLess(max(row["imu_fz_mps2"] for row in rows), 70.)
                if name == "sway":
                    self.assertNotEqual(rows[0]["imu_fx_mps2"], rows[100]["imu_fx_mps2"])
                elif name == "opening":
                    self.assertEqual(model["descent"]["parachute"]["opening_s"], .08)
                elif name == "low":
                    self.assertEqual(truth[950]["altitude_m"], 12.)
                elif name == "wind":
                    self.assertGreater(flight.position[0], 1.)
                elif name == "ring":
                    self.assertAlmostEqual(flight.rest_at - flight.contact_at, 3.)

    def test_normal_repeat_and_absent_events(self):
        state_map = scenario("crane")["states"]
        rows = [{"time_ns": t * 10**9} for t in range(8)]
        replies = "\n".join(f"{state} 0 0 0" for state in (1, 2, 2, 3, 4, 3, 4, 4))
        times, _, requests = collect_replies(replies, rows, state_map)
        self.assertEqual(times["landing_confirmed"], [4, 6])
        normal = evaluate(times, {"release_s": 1, "contact_s": 4, "rest_s": 5}, requests)
        self.assertEqual(normal["descent_detected"]["delay_s"], 0)
        self.assertEqual(normal["landing_confirmed"]["delay_s"], 0)
        self.assertFalse(normal["landing_confirmed"]["missed"])
        for release in (None, 1):
            absent = evaluate(times, {"release_s": release, "contact_s": None, "rest_s": None}, [])
            self.assertEqual(absent["landing_confirmed"]["false_positive_s"], [4, 6])
            self.assertFalse(absent["landing_confirmed"]["missed"])
            self.assertEqual(absent["descent_detected"]["false_positive_s"], [1] if release is None else [])

    def test_csv_matches_native_sdk_input(self):
        # This probe is compiled through the same custom-header path as participant code.
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            header = folder / "probe.hpp"
            header.write_text("""#define MainScaffold UnusedMainTemplate
#include "MainScaffold.h"
#undef MainScaffold
#include <cmath>
class MainScaffold {
public:
    MainOutputs update(const MainInputs& in, float dt) {
        MainOutputs out;
        auto now = in.now.ns;
        auto& imu = in.sensors.imu;
        auto& gnss = in.sensors.gnss;
        auto& baro = in.sensors.barometer;
        bool valid = now == 20'000'000;
        bool acquired = now != 0;
        if (std::abs(dt - .02f) > 1e-8 || in.virtual_landing_confirmed ||
            imu.meta.valid != valid || imu.accel_mps2[2].has_value() != valid ||
            imu.gyro_radps[2].has_value() != valid ||
            imu.meta.received_monotonic_ns.has_value() != acquired ||
            gnss.position.altitude_m != (acquired ? 30 : 0) ||
            std::abs(baro.pressure_pa - (acquired ? 100000 : 0)) > 1e-6 || gnss.fix != valid ||
            (valid && *imu.accel_mps2[2] != 5)) throw 1;
        return out;
    }
};
""", encoding="utf-8")
            cfg = scenario("crane")
            cfg["release"].pop("lifts")
            cfg["duration_s"] = .06
            cfg["release"]["time_s"] = None
            channel = {"delay_s": .02, "max_age_s": .025, "blackouts": [[.001, 1.]]}
            cfg["faults"] = {"imu": channel, "gnss": channel, "barometer": channel}
            profile, model, flight = prepare(cfg, 27)
            profile["imu_accel_range_mps2"] = 5.
            profile["sea_level_pressure_pa"] = 100000. / (1 - 2.25577e-5 * 30.)**5.25588
            rows, wires = zip(*tick_rows(cfg, 27, flight, profile, model))
            self.assertEqual([row["imu_sample_state"] for row in rows], ["missing", "valid", "stale", "stale"])
            self.assertEqual([row["sdk_imu_fz_mps2"] for row in rows], [None, 5., None, None])
            self.assertEqual([row["imu_fz_mps2"] for row in rows], [None, 5., 5., 5.])
            self.assertEqual([row["sdk_gnss_altitude_m"] for row in rows], [0., 30., 30., 30.])
            self.assertTrue(rows[1]["imu_saturated"])
            binary, _ = controller_build(str(header), folder)
            replies = subprocess.run([str(binary)], input="\n".join(wires) + "\n",
                                     text=True, capture_output=True, check=True, timeout=4)
            self.assertEqual(len(replies.stdout.splitlines()), len(rows))

    def test_evaluator_counts_without_acceptance_threshold(self):
        times = {"descent_detected": [1, 3], "landing_candidate": [4], "landing_confirmed": [4]}
        requests = [{"time_s": 4, "deploy": True, "drive": True}]
        result = evaluate(times, {"release_s": 2, "contact_s": 5, "rest_s": 6}, requests)
        self.assertEqual(result["descent_detected"]["delay_s"], 1)
        self.assertEqual(result["descent_detected"]["early_s"], [1])
        self.assertEqual(result["landing_candidate"]["false_positive_s"], [])
        self.assertEqual(result["landing_confirmed"]["false_positive_s"], [4])
        self.assertTrue(result["landing_confirmed"]["missed"])
        self.assertTrue(requests[0]["before_contact"])
        self.assertFalse(requests[0]["executed"])

    def test_reference_and_scaffold_use_real_native_worker(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            cli = Path(__file__).with_name("run.py")
            for name, controller in (("a", "reference"), ("b", "reference"), ("sdk", "sdk")):
                subprocess.run([sys.executable, str(cli), "--controller", controller,
                                "--seed", "33", "--out", str(out / name)], check=True, timeout=30)
            a, b, sdk = [json.loads((out / name / "result.json").read_text()) for name in ("a", "b", "sdk")]
            self.assertEqual(a["trace_sha256"], b["trace_sha256"])
            self.assertEqual(a["acceptance"], "not_scored")
            self.assertEqual(a["unsafe_requests"], 1)
            self.assertTrue(sdk["evaluation"]["landing_confirmed"]["missed"])
            self.assertFalse(sdk["outputs_enabled"])
            for filename in ("sensors.csv", "events.csv"):
                with (out / "a" / filename).open() as stream:
                    exported = list(csv.DictReader(stream))
                self.assertEqual(len(exported), a["ticks"])
                self.assertNotIn("contact_s", exported[0])

    def test_batch_reuses_worker_and_starts_fresh_processes(self):
        cli = Path(__file__).with_name("run.py")
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            header = folder / "logger.hpp"
            header.write_text("""
#define MainScaffold UnusedMainTemplate
#include "MainScaffold.h"
#undef MainScaffold
class MainScaffold {
public:
    MainOutputs update(const MainInputs&, float) {
        if (++ticks == 1) {
            std::cout << "ordinary stdout" << std::endl;
            std::cerr << "ordinary stderr" << std::endl;
        }
        MainOutputs output{};
        output.state = ticks == 1 ? ino::MissionState::Descent : ino::MissionState::Standby;
        return output;
    }
private:
    unsigned ticks{};
};
""", encoding="utf-8")
            worker = folder / "worker"
            subprocess.run([sys.executable, str(cli), "--controller", str(header), "--save-worker",
                            str(worker), "--out", str(folder / "single")], check=True, timeout=30)
            header.unlink()
            batch = folder / "batch"
            subprocess.run([sys.executable, str(cli), "--worker", str(worker), "--scenario", "crane",
                            "--scenario", "no-release", "--seed", "27", "--seed", "33", "--out", str(batch)],
                           check=True, timeout=30)
            summary = json.loads((batch / "summary.json").read_text())
            single = json.loads((folder / "single/result.json").read_text())
            self.assertEqual(len(summary["trials"]), 4)
            self.assertEqual(summary["trials"][0]["trace_sha256"], single["trace_sha256"])
            metrics = summary["evaluation"]["descent_detected"]
            self.assertEqual(metrics["truth_present_trials"], 2)
            self.assertEqual(metrics["early_trials"], 2)
            self.assertEqual(metrics["false_positive_trial_rate"], 1.)
            self.assertEqual(metrics["detection_rate"], 0.)
            for entry in summary["trials"]:
                trial = batch / entry["directory"]
                self.assertEqual((trial / "controller.stdout.log").read_text(), "ordinary stdout\n")
                self.assertEqual((trial / "controller.stderr.log").read_text(), "ordinary stderr\n")

    def test_nominal_reference_mission_with_plot(self):
        cli = Path(__file__).with_name("run.py")
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "mission"
            subprocess.run([sys.executable, str(cli), "--controller", "reference-mission",
                            "--plot", "--out", str(out)], check=True, timeout=30)
            result = json.loads((out / "result.json").read_text())
            self.assertEqual(result["controller"]["kind"], "reference_mission")
            for event in result["evaluation"].values():
                self.assertFalse(event["early_s"])
                self.assertIsNotNone(event["delay_s"])
            self.assertFalse(result["requests"])
            self.assertTrue((out / "timeseries.png").read_bytes().startswith(b"\x89PNG"))


class RunLifecycle(unittest.TestCase):
    cli = Path(__file__).with_name("run.py")

    def short_scenario(self, folder, name="short", **changes):
        cfg = scenario("crane")
        cfg["duration_s"] = .04
        cfg["release"].pop("lifts")
        cfg["release"]["time_s"] = None
        cfg.update(changes)
        path = folder / (name + ".json")
        path.write_text(json.dumps(cfg), encoding="utf-8")
        return path

    def test_preflight_rejects_later_bad_condition_before_build(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            good = self.short_scenario(folder)
            bad = self.short_scenario(folder, "bad", faults={"imu": {"noise_std": [1, 2]}})
            out = folder / "run"
            proc = subprocess.run([sys.executable, str(self.cli), "--controller", "sdk", "--scenario", str(good),
                                   "--scenario", str(bad), "--progress-jsonl", "--out", str(out)],
                                  text=True, capture_output=True, timeout=10)
            self.assertEqual(proc.returncode, 2, proc.stderr)
            lines = [TrialRun.from_json(line) for line in proc.stdout.splitlines()]
            self.assertEqual([line.state for line in lines], ["preparing", "failed"])
            self.assertEqual(lines[-1].finished_trials, 0)
            self.assertIn("noise_std", lines[-1].reason)
            self.assertFalse((out / "build.log").exists())
            self.assertEqual(TrialRun.from_json((out / "trial-run.json").read_text()), lines[-1])

    def test_compiler_failure_preserves_build_log(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            header = folder / "broken.hpp"
            header.write_text("#error Intentional compiler failure", encoding="utf-8")
            out = folder / "run"
            proc = subprocess.run([sys.executable, str(self.cli), "--controller", str(header),
                                   "--scenario", str(self.short_scenario(folder)), "--out", str(out)],
                                  text=True, capture_output=True, timeout=30)
            self.assertEqual(proc.returncode, 2)
            run = TrialRun.from_json((out / "trial-run.json").read_text())
            self.assertEqual(run.state, "failed")
            self.assertIn("build.log", {item.path for item in run.artifacts})
            self.assertIn("Intentional compiler failure", (out / "build.log").read_text())

    @unittest.skipUnless(os.name == "posix", "POSIX process group verification")
    def test_cancel_worker_group_preserves_completed_batch(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            worker = folder / "controller"
            ready = folder / "worker-ready"
            pid_file = folder / "descendant-pid"
            worker.write_text(rf"""#!{sys.executable}
from pathlib import Path
import signal
import subprocess
import sys
out = Path(sys.argv[2])
ready = Path({str(ready)!r})
if ready.exists():
    marker = Path({str(pid_file)!r})
    child = subprocess.Popen([sys.executable, "-c", "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)"])
    marker.write_text(str(child.pid))
    print("worker waiting", flush=True)
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    child.wait()
else:
    ready.touch()
    out.write_text("1 0 0 0\n" * len(sys.stdin.readlines()))
""", encoding="utf-8")
            worker.chmod(0o755)
            (folder / "controller.json").write_text(json.dumps(
                {"binary_sha256": hashlib.sha256(worker.read_bytes()).hexdigest(), "worker_protocol": 2}))
            out = folder / "run"
            cancel_file = folder / "cancel"
            cmd = [sys.executable, str(self.cli), "--worker", str(worker), "--seed", "14", "--seed", "18",
                   "--scenario", str(self.short_scenario(folder)), "--out", str(out),
                   "--project-id", "a" * 32, "--progress-jsonl", "--cancel-file", str(cancel_file)]
            with (folder / "progress.jsonl").open("w+") as progress, subprocess.Popen(
                    cmd, stdout=progress, stderr=subprocess.PIPE, text=True) as proc:
                deadline = time.monotonic() + 15
                try:
                    while not pid_file.exists() and proc.poll() is None and time.monotonic() < deadline:
                        time.sleep(.02)
                finally:
                    cancel_file.touch()
                    _, stderr = proc.communicate(timeout=10)
                progress.seek(0)
                stdout = progress.read()
            self.assertTrue(pid_file.exists(), f"second trial worker was never started: {stderr}")
            self.assertEqual(proc.returncode, 130, stderr)
            lines = [TrialRun.from_json(line) for line in stdout.splitlines()]
            self.assertEqual([line.state for line in lines], ["preparing", "running", "running", "cancelled"])
            run = lines[-1]
            self.assertEqual(run.project_id, "a" * 32)
            self.assertEqual(run.finished_trials, 1)
            self.assertEqual(len(json.loads((out / "summary.json").read_text())["trials"]), 1)
            self.assertTrue((out / "trial-0001/result.json").is_file())
            self.assertFalse((out / "trial-0002").exists())
            self.assertIn(".incomplete-trial/controller.stdout.log", {item.path for item in run.artifacts})
            self.assertTrue((out / ".incomplete-trial/controller.stdout.log").is_file())
            status = Path("/proc") / pid_file.read_text() / "stat"
            try:
                # An orphan zombie can await reaping by the host's init.
                state = status.read_text().split(") ", 1)[1].split()[0]
            except FileNotFoundError:
                state = "Z"
            self.assertEqual(state, "Z")


if __name__ == "__main__":
    unittest.main()
