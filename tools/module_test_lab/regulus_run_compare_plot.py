"""REGULUSの2実験を共通ゴール基準で可視化する。"""

import argparse
import csv
import html
import math
import uuid
from pathlib import Path

from regulus_run_compare import compare_runs


COLORS = ("#1269c7", "#d76a18")
WIDTH = 1100
HEIGHT = 650


def load_track(path):
    """CSVを読み込み、ゴール原点の座標に変換する。"""
    path = Path(path)

    if path.is_symlink() or not path.is_file():
        raise ValueError("CSVがありません、またはリンクです")

    if path.stat().st_size > 50 * 1024 * 1024:
        raise ValueError("CSVが大きすぎます")

    required = {
        "time_ms", "x_m", "y_m",
        "goal_x_m", "goal_y_m", "distance_m",
    }

    times = []
    xs = []
    ys = []
    distances = []

    start_ms = None
    previous_ms = None
    original_goal = None

    with path.open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        reader = csv.DictReader(stream)

        if not required.issubset(reader.fieldnames or []):
            raise ValueError("比較に必要なCSV列がありません")

        for row in reader:
            if len(times) >= 200000:
                raise ValueError("記録点数が多すぎます")

            try:
                t = int(row["time_ms"])
                x = float(row["x_m"])
                y = float(row["y_m"])
                gx = float(row["goal_x_m"])
                gy = float(row["goal_y_m"])
                distance = float(row["distance_m"])
            except (ValueError, TypeError) as exc:
                raise ValueError(
                    "CSV内に数値化できない値があります"
                ) from exc

            if not all(map(
                math.isfinite,
                (x, y, gx, gy, distance),
            )):
                raise ValueError("CSVに非有限値があります")

            if distance < 0:
                raise ValueError("負のゴール距離です")

            if original_goal is None:
                original_goal = (gx, gy)
            elif (
                abs(gx - original_goal[0]) > 1e-5
                or abs(gy - original_goal[1]) > 1e-5
            ):
                raise ValueError(
                    "走行途中でゴール座標が変わっています"
                )

            if previous_ms is not None and t < previous_ms:
                raise ValueError("時刻が逆行しています")

            if start_ms is None:
                start_ms = t

            previous_ms = t

            relative_x = x - gx
            relative_y = y - gy

            geometric_distance = math.hypot(
                relative_x, relative_y
            )

            if abs(geometric_distance - distance) > 0.05:
                raise ValueError(
                    "ゴール相対座標と距離が一致しません"
                )

            times.append((t - start_ms) / 1000.0)
            xs.append(relative_x)
            ys.append(relative_y)
            distances.append(distance)

    if not times:
        raise ValueError("走行CSVが空です")

    return {
        "time": times,
        "x": xs,
        "y": ys,
        "distance": distances,
    }


def _ticks(low, high):
    width = max(high - low, 1e-9)
    ideal = width / 6
    magnitude = 10 ** math.floor(math.log10(ideal))

    step = next(
        n * magnitude
        for n in (1, 2, 5, 10)
        if n * magnitude >= ideal
    )

    start = math.ceil(low / step)
    end = math.floor(high / step)

    return [i * step for i in range(start, end + 1)]


def _header(title):
    safe = html.escape(title)

    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="550" y="42" text-anchor="middle" '
        f'font-size="26" fill="#24354b">{safe}</text>',
    ]


def _axes(parts, xmap, ymap, xlimits, ylimits,
          xlabel, ylabel):
    left, top, right, bottom = 100, 120, 1000, 540

    parts.append(
        f'<rect x="{left}" y="{top}" width="900" '
        f'height="420" fill="none" stroke="#cad5e0"/>'
    )

    for value in _ticks(*xlimits):
        px = xmap(value)
        if not left <= px <= right:
            continue

        parts.append(
            f'<line x1="{px:.2f}" y1="{top}" '
            f'x2="{px:.2f}" y2="{bottom}" '
            f'stroke="#e6edf4"/>'
        )
        parts.append(
            f'<text x="{px:.2f}" y="564" '
            f'text-anchor="middle" font-size="14" '
            f'fill="#45566b">{value:g}</text>'
        )

    for value in _ticks(*ylimits):
        py = ymap(value)
        if not top <= py <= bottom:
            continue

        parts.append(
            f'<line x1="{left}" y1="{py:.2f}" '
            f'x2="{right}" y2="{py:.2f}" '
            f'stroke="#e6edf4"/>'
        )
        parts.append(
            f'<text x="88" y="{py + 5:.2f}" '
            f'text-anchor="end" font-size="14" '
            f'fill="#45566b">{value:g}</text>'
        )

    parts.append(
        f'<text x="550" y="607" text-anchor="middle" '
        f'font-size="17">{html.escape(xlabel)}</text>'
    )
    parts.append(
        f'<text x="100" y="106" '
        f'font-size="15">{html.escape(ylabel)}</text>'
    )


def _path(xvalues, yvalues, xmap, ymap):
    return " ".join(
        f'{"M" if i == 0 else "L"}'
        f'{xmap(x):.2f},{ymap(y):.2f}'
        for i, (x, y) in enumerate(
            zip(xvalues, yvalues)
        )
    )


def _legend(parts, statuses):
    for i, status in enumerate(statuses):
        x = 365 + i * 240
        color = COLORS[i]

        parts.append(
            f'<line x1="{x}" y1="81" '
            f'x2="{x + 30}" y2="81" '
            f'stroke="{color}" stroke-width="4"/>'
        )
        parts.append(
            f'<text x="{x + 40}" y="87" '
            f'font-size="16">実験{"AB"[i]}: '
            f'{html.escape(status)}</text>'
        )


def _radius(record):
    value = record["settings"].get("goal_radius_m", 5.0)
    radius = float(value)

    if not math.isfinite(radius) or radius <= 0:
        raise ValueError("ゴール判定半径が不正です")

    return radius


def trajectory_svg(result, tracks):
    radii = [
        _radius(result["run_a"]),
        _radius(result["run_b"]),
    ]

    xs = [0, -max(radii), max(radii)]
    ys = [0, -max(radii), max(radii)]

    for track in tracks:
        xs.extend(track["x"])
        ys.extend(track["y"])

    pad = max(
        2.0,
        0.07 * max(
            max(xs) - min(xs),
            max(ys) - min(ys),
        ),
    )

    xlo, xhi = min(xs) - pad, max(xs) + pad
    ylo, yhi = min(ys) - pad, max(ys) + pad

    scale = min(
        900 / (xhi - xlo),
        420 / (yhi - ylo),
    )

    center_x = (xlo + xhi) / 2
    center_y = (ylo + yhi) / 2

    def xm(x):
        return 550 + (x - center_x) * scale

    def ym(y):
        return 330 - (y - center_y) * scale

    visible_x = (
        center_x - 450 / scale,
        center_x + 450 / scale,
    )
    visible_y = (
        center_y - 210 / scale,
        center_y + 210 / scale,
    )

    parts = _header("REGULUS Trajectory Comparison")

    _axes(
        parts, xm, ym,
        visible_x, visible_y,
        "East relative to GOAL (m)",
        "North relative to GOAL (m)",
    )

    for i, radius in enumerate(radii):
        if i == 1 and math.isclose(
            radii[0], radii[1], abs_tol=1e-9
        ):
            continue

        color = (
            "#16a34a"
            if math.isclose(radii[0], radii[1])
            else COLORS[i]
        )

        parts.append(
            f'<circle cx="{xm(0):.2f}" '
            f'cy="{ym(0):.2f}" '
            f'r="{radius * scale:.2f}" '
            f'fill="none" stroke="{color}" '
            f'stroke-width="2" stroke-dasharray="7 5"/>'
        )

    for i, track in enumerate(tracks):
        color = COLORS[i]

        parts.append(
            f'<path d="{_path(track["x"], track["y"], xm, ym)}" '
            f'fill="none" stroke="{color}" '
            f'stroke-width="3" stroke-linejoin="round"/>'
        )

        for index, radius in (
            (0, 5),
            (-1, 7),
        ):
            parts.append(
                f'<circle cx="{xm(track["x"][index]):.2f}" '
                f'cy="{ym(track["y"][index]):.2f}" '
                f'r="{radius}" fill="{color}" '
                f'stroke="white" stroke-width="1.5"/>'
            )

    parts.append(
        f'<circle cx="{xm(0):.2f}" cy="{ym(0):.2f}" '
        f'r="5" fill="#d32929"/>'
    )

    _legend(parts, (
        result["run_a"]["status"],
        result["run_b"]["status"],
    ))

    parts.append("</svg>")
    return "\n".join(parts)


def distance_svg(result, tracks):
    radii = [
        _radius(result["run_a"]),
        _radius(result["run_b"]),
    ]

    max_time = max(
        1.0,
        *(track["time"][-1] for track in tracks),
    )
    max_distance = max(
        1.0,
        *radii,
        *(max(track["distance"]) for track in tracks),
    ) * 1.12

    def xm(x):
        return 100 + 900 * x / max_time

    def ym(y):
        return 540 - 420 * y / max_distance

    parts = _header("REGULUS Distance Comparison")

    _axes(
        parts, xm, ym,
        (0, max_time),
        (0, max_distance),
        "Simulation time (s)",
        "Distance to GOAL (m)",
    )

    for i, radius in enumerate(radii):
        if i == 1 and math.isclose(
            radii[0], radii[1], abs_tol=1e-9
        ):
            continue

        color = (
            "#16a34a"
            if math.isclose(radii[0], radii[1])
            else COLORS[i]
        )

        y = ym(radius)

        parts.append(
            f'<line x1="100" y1="{y:.2f}" '
            f'x2="1000" y2="{y:.2f}" '
            f'stroke="{color}" stroke-width="2" '
            f'stroke-dasharray="7 5"/>'
        )

    for i, track in enumerate(tracks):
        color = COLORS[i]

        parts.append(
            f'<path d="{_path(track["time"], track["distance"], xm, ym)}" '
            f'fill="none" stroke="{color}" '
            f'stroke-width="3" stroke-linejoin="round"/>'
        )

        parts.append(
            f'<circle cx="{xm(track["time"][-1]):.2f}" '
            f'cy="{ym(track["distance"][-1]):.2f}" '
            f'r="7" fill="{color}" '
            f'stroke="white" stroke-width="1.5"/>'
        )

    _legend(parts, (
        result["run_a"]["status"],
        result["run_b"]["status"],
    ))

    parts.append("</svg>")
    return "\n".join(parts)


def comparison_html(result):
    def safe(value):
        return html.escape(str(value))

    rows = []

    for row in (
        result["conditions"] + result["metrics"]
    ):
        if row["key"] in {
            "start_lat", "start_lon"
        } and row["a"] is None and row["b"] is None:
            continue

        style = (
            ' style="background:#fff1d7"'
            if row["different"] else ""
        )

        rows.append(
            f"<tr{style}>"
            f'<td>{safe(row["label"])}</td>'
            f'<td>{safe(row["a"])}</td>'
            f'<td>{safe(row["b"])}</td>'
            f'<td>{safe(row["unit"])}</td>'
            "</tr>"
        )

    caution = (
        "複数の条件が異なるため、結果の差を"
        "1つの条件だけの効果とは判断できません。"
        if len(result["changed_conditions"]) > 1
        else "設定差分と走行結果を確認してください。"
    )

    return f'''<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<title>REGULUS 走行実験比較</title>
<style>
body {{
  font-family: sans-serif;
  max-width: 1200px;
  margin: 30px auto;
  padding: 0 18px;
}}
img {{ width: 100%; height: auto; }}
table {{ border-collapse: collapse; width: 100%; }}
th,td {{ border: 1px solid #ccd5df; padding: 8px; }}
th {{ background: #edf3f8; }}
.notice {{ margin: 20px 0; }}
</style>
</head>
<body>
<h1>REGULUS 2D走行実験比較</h1>
<p>実験A: {safe(result["run_a"]["run_id"])}</p>
<p>実験B: {safe(result["run_b"]["run_id"])}</p>
<p class="notice">{safe(caution)}</p>
<h2>共通ゴール基準の走行軌跡</h2>
<img src="trajectory_comparison.svg" alt="走行軌跡比較">
<h2>ゴール距離の時間変化</h2>
<img src="distance_comparison.svg" alt="距離比較">
<h2>実験条件と結果</h2>
<table>
<tr><th>項目</th><th>実験A</th><th>実験B</th><th>単位</th></tr>
{''.join(rows)}
</table>
</body>
</html>
'''


def generate_comparison(folder, first_id, second_id, output):
    """元データを変更せず、新規フォルダに比較結果を保存。"""
    result = compare_runs(folder, first_id, second_id)

    if not result["same_goal"]:
        raise ValueError(
            "ゴール座標が異なる実験は重ね合わせできません"
        )

    tracks = (
        load_track(result["run_a"]["csv_path"]),
        load_track(result["run_b"]["csv_path"]),
    )

    trajectory = trajectory_svg(result, tracks)
    distance = distance_svg(result, tracks)
    page = comparison_html(result)

    output = Path(output)

    # 既存の比較結果は絶対に上書きしない
    output.mkdir(parents=False, exist_ok=False)

    files = {
        "trajectory_comparison.svg": trajectory,
        "distance_comparison.svg": distance,
        "index.html": page,
    }

    for filename, content in files.items():
        with (output / filename).open(
            "x", encoding="utf-8"
        ) as stream:
            stream.write(content)

    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("first_id")
    parser.add_argument("second_id")
    args = parser.parse_args()

    folder = (
        Path(__file__).resolve().parent
        / "closed_loop_runs"
    )
    parent = folder / "comparisons"

    if folder.is_symlink() or parent.is_symlink():
        raise ValueError(
            "比較保存先のシンボリックリンクは禁止します"
        )

    parent.mkdir(exist_ok=True)

    output = parent / (
        "compare_" + uuid.uuid4().hex
    )

    result = generate_comparison(
        folder,
        args.first_id,
        args.second_id,
        output,
    )

    print("===== 実験比較グラフ生成完了 =====")
    print("保存先:", result)
    print("SVG: trajectory_comparison.svg")
    print("SVG: distance_comparison.svg")
    print("HTML: index.html")


if __name__ == "__main__":
    main()
