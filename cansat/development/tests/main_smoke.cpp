#include "MainScaffold.h"

#include <iostream>
#include <type_traits>
#include <utility>

static_assert(std::is_same_v<
    decltype(std::declval<MainScaffold&>().update(std::declval<const MainInputs&>(), 0.05f)),
    MainOutputs>);

int main() {
    MainScaffold controller;
    MainInputs inputs{};
    inputs.now = {ino::ClockDomain::Simulation, 2000000000};
    // A last known position remains in memory after the GNSS fix is lost.
    inputs.sensors.gnss.meta.stamp = {ino::ClockDomain::Simulation, 100000000};
    inputs.sensors.gnss.position = {30.0, 131.0, 20.0};
    const auto output = controller.update(inputs, 0.05f);
    if (output.drive.enable || output.deploy) {
        std::cerr << "Stale invalid GNSS, no landing or deployment: drive/deploy requested\n";
        return 1;
    }
    auto& snapshot = inputs.sensors;
    snapshot.imu.meta.valid = snapshot.barometer.meta.valid = snapshot.gnss.meta.valid = true;
    snapshot.imu.accel_mps2 = {1., 2., 3.};
    snapshot.imu.gyro_radps = {4., 5., 6.};
    snapshot.barometer.pressure_pa = 99800;
    snapshot.gnss.fix = true;
    controller.update(inputs, 0.05f);
    const auto& sample = controller.sensorReadings();
    if (sample.acceleration_mps2 != ino::Vec3{1., 2., 3.}
        || sample.angular_velocity_radps != ino::Vec3{4., 5., 6.}
        || sample.pressure_pa != 99800 || !sample.position || sample.position->altitude_m != 20) {
        std::cerr << "Valid sensor readings did not reach Main\n";
        return 1;
    }

    snapshot.imu.accel_mps2[1].reset();
    snapshot.barometer.meta.valid = snapshot.gnss.fix = false;
    const auto missing = controller.update(inputs, 0.05f);
    if (sample.acceleration_mps2 || !sample.angular_velocity_radps || sample.pressure_pa
        || sample.position || missing.drive.enable || missing.deploy || missing.capture) {
        std::cerr << "Unavailable readings or actuator requests after input loss\n";
        return 1;
    }
    return 0;
}
