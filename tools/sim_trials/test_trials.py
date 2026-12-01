import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from run import evaluate, prepare, scenario, tick_rows


class Trials(unittest.TestCase):
    def test_timeline_boundaries_and_sensor_faults(self):
        for name in ("crane", "sensor-faults", "no-release", "no-contact"):
            with self.subTest(name=name):
                cfg = scenario(name)
                profile, model, flight = prepare(cfg, 27)
                rows = [row for row, _ in tick_rows(cfg, 27, flight, profile, model)]
                self.assertEqual(flight.released_at, None if name == "no-release" else 2.)
                if name in ("no-release", "no-contact"):
                    self.assertIsNone(flight.contact_at)
                else:
                    self.assertGreater(flight.rest_at, flight.contact_at)
                if name == "sensor-faults":
                    self.assertTrue(any(not row["gnss_valid"] and row["time_ns"] == 6_000_000_000
                                        for row in rows))
                    self.assertTrue(any(row["imu_received_ns"] > row["imu_stamp_ns"]
                                        for row in rows if row["imu_valid"]))
                else:
                    self.assertAlmostEqual(rows[0]["imu_fz_mps2"], 9.81)
                    if name == "crane":
                        # Vertical motion is approximately free fall immediately after release.
                        self.assertLess(abs(rows[102]["imu_fz_mps2"]), 1.)
                        self.assertAlmostEqual(rows[-1]["imu_fz_mps2"], 9.81)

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


if __name__ == "__main__":
    unittest.main()
