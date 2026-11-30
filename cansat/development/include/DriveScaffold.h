#pragma once
#include "ScaffoldResult.h"
#include "ino/types.hpp"

struct DriveInputs {
    std::optional<ino::DriveCommand> command; ino::EncoderData encoder;
    ino::DriveSettings settings; ino::Stamp now;
};
struct DriveOutputs {
    ino::DriveStatus status;
    std::optional<std::array<double, 2>> target_mps, motor_pwm;
    std::optional<std::array<double, 2>> simulated_twist;
    ino::Error diagnostic{ino::Error::NotImplemented};
};

class DriveScaffold {
public:
    DriveOutputs update(const DriveInputs&, float) {
        // TODO: Implement differential kinematics, encoder conversion, limits and speed control.
        return {};
    }

    ScaffoldResult configureMotorDriver() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult setPwm() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult driveForward() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult driveReverse() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult turn() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult stop() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult manageDeployment() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult trackState() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult handleCan() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult validateCommand() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult checkExpiry() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult safeStop() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult assessFault() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult recover() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult measurePerformance() { return ScaffoldResult::NotImplemented; }
};
