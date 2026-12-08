#include "DriveScaffold.h"

#include <iostream>
#include <type_traits>
#include <utility>

static_assert(std::is_same_v<
    decltype(std::declval<DriveScaffold&>().update(std::declval<const DriveInputs&>(), 0.05f)),
    DriveOutputs>);

bool drives(const std::optional<std::array<double, 2>>& pair) {
    return pair && ((*pair)[0] != 0.0 || (*pair)[1] != 0.0);
}

int main() {
    DriveScaffold controller;
    DriveInputs inputs{};
    inputs.now = {ino::ClockDomain::Monotonic, 1000000000};
    inputs.settings.track_width_m = 0.5;
    inputs.settings.max_linear_mps = 1.0;
    inputs.settings.max_angular_radps = 1.0;
    const auto idle = controller.update(inputs, 0.05f);
    if (drives(idle.target_mps) || drives(idle.motor_pwm) || drives(idle.simulated_twist)) {
        std::cerr << "Missing command produced drive output\n";
        return 1;
    }

    ino::DriveCommand command{{ino::protocol_version, {1, 2, 3}, 1, inputs.now},
                              1, 0.25, 0.0, ino::command_lifetime_ms, true};
    inputs.command = command;
    const auto forward = controller.update(inputs, 0.05f);
    if (!forward.target_mps || (*forward.target_mps)[0] != 0.25 || (*forward.target_mps)[1] != 0.25
        || !forward.simulated_twist || (*forward.simulated_twist)[0] != 0.25
        || (*forward.simulated_twist)[1] != 0.0 || forward.motor_pwm
        || forward.diagnostic != ino::Error::None) {
        std::cerr << "Fresh straight command did not produce the expected simulation targets\n";
        return 1;
    }
    inputs.now.ns += static_cast<std::int64_t>(command.valid_for_ms) * 1000000;
    const auto expired = controller.update(inputs, 0.05f);
    if (drives(expired.target_mps) || drives(expired.motor_pwm) || drives(expired.simulated_twist)) {
        std::cerr << "Command at expiry produced drive output\n";
        return 1;
    }
    return 0;
}
