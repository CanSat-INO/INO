#include "MainScaffold.h"

#include <cmath>

namespace {
std::optional<ino::Vec3> readAxes(const std::array<std::optional<double>, 3>& axes) {
    ino::Vec3 values{};
    for (std::size_t axis = 0; axis < values.size(); ++axis) {
        if (!axes[axis] || !std::isfinite(*axes[axis])) return std::nullopt;
        values[axis] = *axes[axis];
    }
    return values;
}
} // namespace

void MainScaffold::sampleSensors(const ino::SensorSnapshot& sensors) {
    readings_ = {};
    if (sensors.imu.meta.valid) {
        readings_.acceleration_mps2 = readAxes(sensors.imu.accel_mps2);
        readings_.angular_velocity_radps = readAxes(sensors.imu.gyro_radps);
    }
    if (sensors.barometer.meta.valid && std::isfinite(sensors.barometer.pressure_pa)
        && sensors.barometer.pressure_pa > 0) {
        readings_.pressure_pa = sensors.barometer.pressure_pa;
    }
    const auto& fix = sensors.gnss;
    if (fix.meta.valid && fix.fix && std::isfinite(fix.position.latitude_deg)
        && std::isfinite(fix.position.longitude_deg) && std::isfinite(fix.position.altitude_m)
        && std::abs(fix.position.latitude_deg) <= 90 && std::abs(fix.position.longitude_deg) <= 180) {
        readings_.position = fix.position;
    }
}

MainOutputs MainScaffold::update(const MainInputs& inputs, float dt) {
    // TODO: Main担当: センサーの有効性・鮮度を確認し、状態遷移と展開・走行・撮影・停止要求を担当する。
    // 未実装の間は安全な既定出力を返す。
    sampleSensors(inputs.sensors);
    // Main担当は readings_ の取得済み値から落下・着地を判定する。
    (void)dt;
    return {};
}

ScaffoldResult MainScaffold::sampleSensors() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::calibrate() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::assessSensorQuality() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::estimatePose() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::evaluateRelease() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::evaluateLanding() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::manageSeparation() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::manageDeployment() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::stepMission() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::selectMissionMode() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::navigate() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::computeGoalBearing() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::assessStuck() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::recoverMotion() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::handleCan() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::handleTwelite() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::manageCommand() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::manageCapture() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::reconcileTime() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::restoreState() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::saveState() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::logSensors() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult MainScaffold::assessHealth() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}
