#include "DriveScaffold.h"
#include "DriveKinematics.h"
#include "ino/safety.hpp"

DriveOutputs DriveScaffold::update(const DriveInputs& inputs, float dt) {
    DriveOutputs output{};
    if (!inputs.command) return output;
    // The transport provides a command accepted by its session and deployment gate.
    const auto& command = *inputs.command;
    const auto& header = command.header;
    if (!command.enable || header.version != ino::protocol_version || !command.command_id
        || !header.sequence || !header.session.mission_id || !header.session.sender_boot_id
        || !header.session.receiver_boot_id) {
        output.diagnostic = ino::Error::InvalidCommand;
        return output;
    }
    if (inputs.now.domain != ino::ClockDomain::Monotonic
        || command.valid_for_ms > ino::command_lifetime_ms
        || !ino::isFresh(header.stamp, inputs.now, std::int64_t{command.valid_for_ms} * 1000000)) {
        output.diagnostic = ino::Error::StaleCommand;
        return output;
    }
    const auto& settings = inputs.settings;
    const ino::VelocityLimits limits{settings.max_linear_mps.value_or(0),
                                     settings.max_angular_radps.value_or(0)};
    if (!std::isfinite(dt) || dt <= 0 || !limits.valid() || !settings.track_width_m) {
        output.diagnostic = ino::Error::InvalidConfiguration;
        return output;
    }
    if (!limits.allows(command.linear_mps, command.angular_radps)) {
        output.diagnostic = ino::Error::InvalidCommand;
        return output;
    }
    output.target_mps = ino::drive::trackSpeeds(command.linear_mps, command.angular_radps,
                                                *settings.track_width_m);
    if (!output.target_mps) {
        output.diagnostic = ino::Error::InvalidConfiguration;
        return output;
    }
    output.simulated_twist = std::array<double, 2>{command.linear_mps, command.angular_radps};
    output.diagnostic = ino::Error::None;
    return output;
}

ScaffoldResult DriveScaffold::configureMotorDriver() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::setPwm() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::driveForward() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::driveReverse() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::turn() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::stop() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::manageDeployment() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::trackState() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::handleCan() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::validateCommand() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::checkExpiry() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::safeStop() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::assessFault() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::recover() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::measurePerformance() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}
