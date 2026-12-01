"""Render trial evidence with the non-interactive matplotlib backend."""

import csv
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def render(folder):
    def read(name):
        with (folder / name).open(newline="", encoding="utf-8") as stream:
            return list(csv.DictReader(stream))

    def values(rows, name, valid=None):
        return [float(row[name]) if row[name] and
                (valid is None or row[valid] == "True") else float("nan") for row in rows]

    sensors = read("sensors.csv")
    truth = read("ground_truth.csv")
    events = read("events.csv")
    moments = json.loads((folder / "ground_truth.json").read_text(encoding="utf-8"))
    t = [int(row["time_ns"]) / 1e9 for row in sensors]
    state_names = list(dict.fromkeys(row["state"] for row in events))
    figure, panels = plt.subplots(4, 1, figsize=(11, 8), sharex=True, layout="constrained")
    panels[0].plot(t, values(truth, "altitude_m"), label="Ground truth z")
    panels[0].plot(t, values(sensors, "sdk_gnss_altitude_m", "gnss_valid"), label="Valid GNSS altitude")
    panels[0].set_ylabel("Altitude (m)")
    panels[1].plot(t, values(sensors, "sdk_imu_fz_mps2"), label="SDK body z specific force")
    panels[1].plot(t, values(truth, "vertical_accel_mps2"), label="Ground truth vertical acceleration")
    panels[1].set_ylabel("m/s²")
    panels[2].plot(t, values(sensors, "sdk_barometer_pressure_pa", "barometer_valid"), label="Valid pressure")
    panels[2].set_ylabel("Pressure (Pa)")
    panels[3].step(t, [state_names.index(row["state"]) for row in events], where="post")
    panels[3].set_yticks(range(len(state_names)), state_names)
    panels[3].set_xlabel("Simulation time (s)")
    for panel in panels:
        for key, color in (("release_s", "C3"), ("contact_s", "C4"), ("rest_s", "C5")):
            if moments[key] is not None:
                panel.axvline(moments[key], color=color, linestyle="--", linewidth=.8,
                             label=key.removesuffix("_s") if panel is panels[0] else None)
        panel.grid(alpha=.2)
    for panel in panels[:3]:
        panel.legend(loc="best")
    figure.savefig(folder / "timeseries.png", dpi=130)
    plt.close(figure)
