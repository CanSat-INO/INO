import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from run import CASES, collect_replies, controller_build, evaluate, prepare, scenario, tick_rows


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


if __name__ == "__main__":
    unittest.main()
