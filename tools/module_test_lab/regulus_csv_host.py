"""REGULUS実コードにCSVの仮想センサー値を入力するPC試験。"""

import argparse
import csv
from hashlib import sha256
import math
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from regulus_mission_host import ARDUINO, PREFERENCES


COMMANDS = {
    "SELECT_DEVELOPMENT_MODE": 1,
    "SELECT_MISSION_MODE": 2,
    "START_LAUNCH": 3,
    "CLEAR_FAILSAFE": 4,
    "RESUME_LANDED": 5,
    "SET_GOAL_COORDINATE": 6,
    "CONFIRM_DEPLOYED": 7,
    "CONFIRM_LANDED": 8,
}

STATES = (
    "BOOT", "LAUNCH_STANDBY", "LAUNCH", "DEPLOYED",
    "LANDED", "RUNNING", "FINISHED", "FAILSAFE",
)

MOTORS = (
    "STOPPED", "FORWARD", "TURN_LEFT", "TURN_RIGHT",
)

COLUMNS = (
    "time_ms", "command", "goal_latitude", "goal_longitude",
    "imu_valid", "ax", "ay", "az", "gx", "gy", "gz",
    "baro_valid", "altitude_m",
    "gnss_valid", "gnss_fix", "latitude", "longitude",
    "mag_valid", "heading_deg", "battery_v",
    "expected_state", "expected_motor",
)

HOST = r'''
#include <iostream>
#include <cstdint>
#include "MissionController.h"
#include "MissionConfig.h"

static MotorDriveState observed_motor = MotorDriveState::STOPPED;

uint32_t millis() { return 0; }

void MotorController::begin() { stop(); }

void MotorController::stop() {
    state_ = MotorDriveState::STOPPED;
    observed_motor = state_;
}
void MotorController::forward() {
    state_ = MotorDriveState::FORWARD;
    observed_motor = state_;
}
void MotorController::turnLeft() {
    state_ = MotorDriveState::TURN_LEFT;
    observed_motor = state_;
}
void MotorController::turnRight() {
    state_ = MotorDriveState::TURN_RIGHT;
    observed_motor = state_;
}

bool update_mission_status(
    MissionState, MissionSubState, OperationMode
) { return true; }

bool update_failsafe_reason(FailsafeReason) {
    return true;
}

bool update_navigation_status(
    bool, double, double, float, uint8_t, uint8_t
) { return true; }

int main() {
    MissionController mission;
    mission.begin();

    CanSatData_t data{};
    uint32_t time_ms = 0;

    int command = 0, has_goal = 0;
    int imu_valid = 0, baro_valid = 0;
    int gnss_valid = 0, gnss_fix = 0, mag_valid = 0;

    double goal_lat = 0, goal_lon = 0;
    double ax = 0, ay = 0, az = 0;
    double gx = 0, gy = 0, gz = 0;
    double baro_alt = 0;
    double latitude = 0, longitude = 0;
    double heading = 0, battery = 0;

    unsigned row_number = 0;

    while (
        std::cin
        >> time_ms >> command >> has_goal
        >> goal_lat >> goal_lon
        >> imu_valid >> ax >> ay >> az
        >> gx >> gy >> gz
        >> baro_valid >> baro_alt
        >> gnss_valid >> gnss_fix
        >> latitude >> longitude
        >> mag_valid >> heading >> battery
    ) {
        data.imu.is_valid = imu_valid != 0;
        data.imu.ax = static_cast<float>(ax);
        data.imu.ay = static_cast<float>(ay);
        data.imu.az = static_cast<float>(az);
        data.imu.gx = static_cast<float>(gx);
        data.imu.gy = static_cast<float>(gy);
        data.imu.gz = static_cast<float>(gz);

        data.baro.is_valid = baro_valid != 0;
        data.baro.altitude = static_cast<float>(baro_alt);

        data.gnss.is_valid = gnss_valid != 0;
        data.gnss.fix = gnss_fix != 0;
        data.gnss.latitude = latitude;
        data.gnss.longitude = longitude;

        data.mag.is_valid = mag_valid != 0;
        data.mag.heading = static_cast<float>(heading);

        data.sys.battery_voltage = static_cast<float>(battery);

        bool command_ok = true;

        if (command != 0) {
            command_ok = mission.handleCommand(
                static_cast<uint8_t>(command),
                time_ms,
                has_goal != 0,
                goal_lat,
                goal_lon
            );
        }

        mission.update(data, time_ms);

        std::cout
            << "ROW " << row_number
            << " " << static_cast<int>(mission.state())
            << " " << static_cast<int>(observed_motor)
            << " " << (command_ok ? 1 : 0)
            << '\n';

        ++row_number;
    }

    if (!std::cin.eof()) {
        std::cerr << "Invalid numeric input\n";
        return 2;
    }

    return 0;
}
'''


def value(row, name):
    result = row.get(name)
    return "" if result is None else str(result).strip()


def number(row, name):
    raw = value(row, name)
    try:
        result = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} に数値が必要です") from exc

    if not math.isfinite(result):
        raise ValueError(f"{name} に非有限値は使用できません")

    return result


def flag(row, name):
    raw = value(row, name)
    if raw not in ("0", "1"):
        raise ValueError(f"{name} は0または1で指定してください")
    return int(raw)


def load_scenario(csv_path):
    if csv_path.stat().st_size > 2_000_000:
        raise ValueError("CSVサイズが2MBを超えています")

    with csv_path.open(
        "r", encoding="utf-8-sig", newline=""
    ) as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []

        if len(headers) != len(set(headers)):
            raise ValueError("CSVに重複した列名があります")

        missing = set(COLUMNS) - set(headers)
        if missing:
            raise ValueError(
                "不足列: " + ", ".join(sorted(missing))
            )

        source_rows = list(reader)

    if not 1 <= len(source_rows) <= 2000:
        raise ValueError("データ行数は1〜2000行にしてください")

    expected = []
    input_lines = []
    previous_time = -1

    for index, row in enumerate(source_rows, start=1):
        try:
            if None in row:
                raise ValueError("列数が一致していません")

            raw_time = value(row, "time_ms")
            time_ms = int(raw_time)

            if str(time_ms) != raw_time:
                raise ValueError("time_ms は整数で指定してください")

            if time_ms <= previous_time or time_ms > 4294967295:
                raise ValueError("時刻は昇順のuint32値が必要です")

            previous_time = time_ms

            state = value(row, "expected_state")
            motor = value(row, "expected_motor")

            if state not in STATES:
                raise ValueError("expected_state が不正です")

            if motor not in MOTORS:
                raise ValueError("expected_motor が不正です")

            command = value(row, "command")
            if command and command not in COMMANDS:
                raise ValueError(f"未対応のコマンド: {command}")

            command_id = COMMANDS.get(command, 0)
            goal_lat_raw = value(row, "goal_latitude")
            goal_lon_raw = value(row, "goal_longitude")

            if command == "SET_GOAL_COORDINATE":
                if not goal_lat_raw or not goal_lon_raw:
                    raise ValueError("ゴール座標が必要です")
                goal_lat = number(row, "goal_latitude")
                goal_lon = number(row, "goal_longitude")
                if not (-90 <= goal_lat <= 90):
                    raise ValueError("ゴール緯度が範囲外です")
                if not (-180 <= goal_lon <= 180):
                    raise ValueError("ゴール経度が範囲外です")
                has_goal = 1
            else:
                if goal_lat_raw or goal_lon_raw:
                    raise ValueError(
                        "ゴール座標はSET_GOAL_COORDINATE行で指定してください"
                    )
                goal_lat, goal_lon, has_goal = 0.0, 0.0, 0

            imu_valid = flag(row, "imu_valid")
            baro_valid = flag(row, "baro_valid")
            gnss_valid = flag(row, "gnss_valid")
            gnss_fix = flag(row, "gnss_fix")
            mag_valid = flag(row, "mag_valid")

            ax = number(row, "ax")
            ay = number(row, "ay")
            az = number(row, "az")
            gx = number(row, "gx")
            gy = number(row, "gy")
            gz = number(row, "gz")
            baro_alt = number(row, "altitude_m")

            latitude = number(row, "latitude")
            longitude = number(row, "longitude")
            heading = number(row, "heading_deg")
            battery = number(row, "battery_v")

            if not -90 <= latitude <= 90:
                raise ValueError("緯度が範囲外です")
            if not -180 <= longitude <= 180:
                raise ValueError("経度が範囲外です")

            values = [
                time_ms, command_id, has_goal,
                goal_lat, goal_lon,
                imu_valid, ax, ay, az, gx, gy, gz,
                baro_valid, baro_alt,
                gnss_valid, gnss_fix,
                latitude, longitude,
                mag_valid, heading, battery,
            ]

            input_lines.append(
                " ".join(str(v) for v in values)
            )
            expected.append({
                "time_ms": time_ms,
                "state": state,
                "motor": motor,
                "has_command": bool(command),
            })

        except (ValueError, TypeError) as exc:
            raise ValueError(
                f"CSVデータ行 {index}: {exc}"
            ) from exc

    return expected, "\n".join(input_lines) + "\n"


def source_hashes(project):
    names = (
        "src/MissionController.cpp",
        "src/MissionState.cpp",
        "include/MissionController.h",
        "include/MissionState.h",
        "include/MissionConfig.h",
        "include/CanSatData.h",
        "include/MotorController.h",
    )
    return {
        name: sha256(
            (project / name).read_bytes()
        ).hexdigest()
        for name in names
    }


def run(project, scenario):
    required = (
        "platformio.ini",
        "src/MissionController.cpp",
        "src/MissionState.cpp",
        "include/MissionController.h",
        "include/MissionState.h",
        "include/MissionConfig.h",
        "include/CanSatData.h",
        "include/MotorController.h",
    )

    for name in required:
        if not (project / name).is_file():
            print("ERROR: 必須ファイルなし:", name)
            return 3

    if not scenario.is_file():
        print("ERROR: CSVが見つかりません:", scenario)
        return 3

    try:
        expected, stdin_data = load_scenario(scenario)
    except (ValueError, OSError) as exc:
        print("CSV VALIDATION FAILED:", exc)
        return 3

    compiler = shutil.which("g++")
    if not compiler:
        print("ERROR: g++が見つかりません")
        return 3

    before = source_hashes(project)

    try:
        with TemporaryDirectory(prefix="regulus-csv-host-") as tmp:
            work = Path(tmp)

            (work / "Arduino.h").write_text(
                ARDUINO, encoding="utf-8"
            )
            (work / "Preferences.h").write_text(
                PREFERENCES, encoding="utf-8"
            )
            (work / "csv_host.cpp").write_text(
                HOST, encoding="utf-8"
            )

            binary = work / "csv_host"

            command = [
                compiler, "-std=c++17", "-O0",
                "-Wall", "-Wextra",
                "-I", str(work),
                "-I", str(project / "include"),
                str(project / "src/MissionController.cpp"),
                str(project / "src/MissionState.cpp"),
                str(work / "csv_host.cpp"),
                "-o", str(binary),
            ]

            built = subprocess.run(
                command, capture_output=True,
                text=True, cwd=work, timeout=30
            )

            if built.returncode != 0:
                print("COMPILE FAILED")
                print(built.stderr)
                return 2

            result = subprocess.run(
                [str(binary)],
                input=stdin_data,
                capture_output=True,
                text=True, cwd=work, timeout=15
            )

    except (OSError, subprocess.TimeoutExpired) as exc:
        print("EXECUTION ERROR:", exc)
        return 3

    if result.returncode != 0:
        print("EXECUTION FAILED")
        print(result.stdout)
        print(result.stderr)
        return 3

    output_rows = result.stdout.strip().splitlines()

    if len(output_rows) != len(expected):
        print("FAIL: 入力行数と実行結果の行数が違います")
        print("入力:", len(expected))
        print("出力:", len(output_rows))
        print(result.stdout)
        return 1

    failures = 0

    print("===== CSV仮想ミッション試験 =====")

    for index, (line, want) in enumerate(
        zip(output_rows, expected)
    ):
        parts = line.split()

        try:
            if len(parts) != 5 or parts[0] != "ROW":
                raise ValueError("実行結果の形式が不正です")

            actual_index = int(parts[1])
            actual_state = STATES[int(parts[2])]
            actual_motor = MOTORS[int(parts[3])]
            command_ok = int(parts[4])

            if actual_index != index:
                raise ValueError("行番号が一致しません")
            if command_ok not in (0, 1):
                raise ValueError("コマンド結果が不正です")

        except (ValueError, IndexError) as exc:
            print(f"FAIL: 出力行 {index + 1}: {exc}")
            failures += 1
            continue

        ok = (
            actual_state == want["state"]
            and actual_motor == want["motor"]
            and (not want["has_command"] or command_ok == 1)
        )

        if not ok:
            failures += 1

        print(
            f"{'PASS' if ok else 'FAIL'}: "
            f"{want['time_ms']:>6} ms "
            f"期待={want['state']}/{want['motor']} "
            f"実際={actual_state}/{actual_motor}"
            + (
                " コマンド拒否"
                if want["has_command"] and command_ok == 0
                else ""
            )
        )

    after = source_hashes(project)
    unchanged = before == after

    if not unchanged:
        print("FAIL: 試験前後でソースが変化しています")
        failures += 1

    print()
    print("データ行数:", len(expected))
    print("失敗件数:", failures)
    print("ソース変更なし:", unchanged)
    print(
        "MissionController SHA256:",
        before["src/MissionController.cpp"]
    )
    print("RESULT:", "PASS" if failures == 0 else "FAIL")

    return 0 if failures == 0 else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("project")
    parser.add_argument("scenario")
    parser.add_argument("--trust-cpp", action="store_true")
    args = parser.parse_args()

    if not args.trust_cpp:
        parser.error(
            "信頼できるC++コードの実行には明示的な同意が必要です"
        )

    return run(
        Path(args.project).expanduser().resolve(),
        Path(args.scenario).expanduser().resolve(),
    )


if __name__ == "__main__":
    raise SystemExit(main())
