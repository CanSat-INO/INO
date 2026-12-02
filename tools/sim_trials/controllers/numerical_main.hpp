#pragma once

#include <cstdint>
#include <iostream>
#include <sstream>
#include <string>

#ifdef INO_TRIAL_CONTROLLER_HEADER
#include INO_TRIAL_CONTROLLER_HEADER
#else
#include "MainScaffold.h"
#endif

namespace ino_trial {
inline bool metadata(std::istream& in, ino::SampleMeta& meta) {
    int present{};
    std::int64_t stamp{}, received{};
    if (!(in >> present >> meta.valid >> stamp >> received >> meta.sequence)) return false;
    if (present) {
        meta.source = ino::Source::ManualFixture; // Synthetic numerical sensor.
        meta.calibration = ino::Calibration::Raw;
        meta.stamp = {ino::ClockDomain::Simulation, stamp};
        meta.received_monotonic_ns = received; // Virtual clock, never host time.
    }
    return true;
}

inline int runMain(std::ostream& response = std::cout) {
    MainScaffold controller;
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream in(line);
        MainInputs inputs{};
        std::int64_t now{};
        float dt{};
        if (!(in >> now >> dt) || now < 0 || !(dt > 0)) return 2;
        inputs.now = {ino::ClockDomain::Monotonic, now};
        auto& imu = inputs.sensors.imu;
        auto& gnss = inputs.sensors.gnss;
        auto& baro = inputs.sensors.barometer;
        ino::Vec3 acceleration{}, gyro{};
        if (!metadata(in, imu.meta) ||
            !(in >> acceleration[0] >> acceleration[1] >> acceleration[2] >> gyro[0] >> gyro[1] >> gyro[2]) ||
            !metadata(in, gnss.meta) ||
            !(in >> gnss.position.latitude_deg >> gnss.position.longitude_deg >> gnss.position.altitude_m) ||
            !metadata(in, baro.meta) || !(in >> baro.pressure_pa)) return 2;
        imu.frame = "base_link";
        if (imu.meta.valid) {
            for (std::size_t axis = 0; axis < 3; ++axis) {
                imu.accel_mps2[axis] = acceleration[axis];
                imu.gyro_radps[axis] = gyro[axis];
            }
        }
        gnss.fix = gnss.meta.valid;
        // Virtual confirmations remain false. Requests are observed, never executed.
        const auto output = controller.update(inputs, dt);
        response << static_cast<int>(output.state) << ' ' << output.deploy.has_value() << ' '
                  << output.drive.enable << ' ' << static_cast<int>(output.diagnostic) << '\n';
    }
    response.flush();
    return response ? 0 : 2;
}
}
