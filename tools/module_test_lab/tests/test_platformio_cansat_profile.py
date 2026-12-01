"""CanSat用PlatformIOコード分類の自動テスト。"""

import pytest

from platformio_cansat_profile import classify


@pytest.fixture
def project(tmp_path):
    src = tmp_path / "src"
    include = tmp_path / "include"

    src.mkdir()
    include.mkdir()

    (src / "MissionController.cpp").write_text(
        "// test", encoding="utf-8"
    )
    (src / "MissionState.cpp").write_text(
        "// test", encoding="utf-8"
    )
    (include / "MissionController.h").write_text(
        "void update(const CanSatData_t &data, "
        "unsigned int now);",
        encoding="utf-8",
    )

    return tmp_path


@pytest.mark.parametrize(
    "environment,filters,expected",
    [
        (
            "firmware",
            "+<firmware/> +<tasks/> "
            "+<MissionController.cpp> "
            "+<MissionState.cpp> -<bringup/>",
            "ミッション制御・統合",
        ),
        (
            "freertos_flight_mock",
            "+<firmware/> +<tasks/> "
            "+<MissionController.cpp> "
            "+<MissionState.cpp>",
            "ミッション制御・模擬環境",
        ),
        (
            "imu_test",
            "+<bringup/imu_test.cpp>",
            "センサー単体",
        ),
        (
            "motor_test",
            "+<bringup/motor_test.cpp>",
            "モーター単体",
        ),
        (
            "espnow_receiver",
            "+<receiver/>",
            "通信受信",
        ),
    ],
)
def test_environment_classification(
    project, environment, filters, expected
):
    role, _ = classify(project, environment, filters)
    assert role == expected


def test_excluded_bringup_is_not_sensor(project):
    filters = (
        "+<firmware/> +<MissionController.cpp> "
        "+<MissionState.cpp> -<bringup/>"
    )

    role, _ = classify(project, "firmware", filters)

    assert role == "ミッション制御・統合"
