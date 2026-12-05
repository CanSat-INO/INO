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
    DriveOutputs update(const DriveInputs& inputs, float dt);

    ScaffoldResult configureMotorDriver();
    ScaffoldResult setPwm();
    ScaffoldResult driveForward();
    ScaffoldResult driveReverse();
    ScaffoldResult turn();
    ScaffoldResult stop();
    ScaffoldResult manageDeployment();
    ScaffoldResult trackState();
    ScaffoldResult handleCan();
    ScaffoldResult validateCommand();
    ScaffoldResult checkExpiry();
    ScaffoldResult safeStop();
    ScaffoldResult assessFault();
    ScaffoldResult recover();
    ScaffoldResult measurePerformance();
};
