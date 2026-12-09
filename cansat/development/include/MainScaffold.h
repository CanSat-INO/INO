#pragma once
#include "ScaffoldResult.h"
#include "ino/types.hpp"

struct MainInputs {
    ino::SensorSnapshot sensors; ino::DriveStatus drive; ino::CameraStatus camera;
    std::optional<ino::GoalPosition> goal; ino::Mode mode{ino::Mode::Basic}; ino::Stamp now;
    ino::Session drive_session;
    std::uint64_t next_drive_sequence{};
    ino::DriveCommand makeDriveCommand(double linear, double angular,
                                       std::uint32_t lifetime_ms = ino::command_lifetime_ms) const {
        return {{ino::protocol_version, drive_session, next_drive_sequence, now},
                next_drive_sequence, linear, angular, lifetime_ms, true};
    }
    bool virtual_release_confirmed{}, virtual_landing_confirmed{}, virtual_deployment_confirmed{};
};
struct MainOutputs {
    ino::DriveCommand drive; std::optional<ino::CaptureRequest> capture;
    std::optional<ino::DeployRequest> deploy; ino::MissionState state{ino::MissionState::Boot};
    std::optional<ino::Stop> stop_request;
    ino::Error diagnostic{ino::Error::NotImplemented};
};

// Values usable in the current control cycle. Missing readings stay empty.
struct MainSensorReadings {
    std::optional<ino::Vec3> acceleration_mps2, angular_velocity_radps;
    std::optional<double> pressure_pa;
    std::optional<ino::Geographic> position;
};

class MainScaffold {
    MainSensorReadings readings_;

public:
    MainOutputs update(const MainInputs& inputs, float dt);

    const MainSensorReadings& sensorReadings() const { return readings_; }
    void sampleSensors(const ino::SensorSnapshot& sensors);
    ScaffoldResult sampleSensors();
    ScaffoldResult calibrate();
    ScaffoldResult assessSensorQuality();
    ScaffoldResult estimatePose();
    ScaffoldResult evaluateRelease();
    ScaffoldResult evaluateLanding();
    ScaffoldResult manageSeparation();
    ScaffoldResult manageDeployment();
    ScaffoldResult stepMission();
    ScaffoldResult selectMissionMode();
    ScaffoldResult navigate();
    ScaffoldResult computeGoalBearing();
    ScaffoldResult assessStuck();
    ScaffoldResult recoverMotion();
    ScaffoldResult handleCan();
    ScaffoldResult handleTwelite();
    ScaffoldResult manageCommand();
    ScaffoldResult manageCapture();
    ScaffoldResult reconcileTime();
    ScaffoldResult restoreState();
    ScaffoldResult saveState();
    ScaffoldResult logSensors();
    ScaffoldResult assessHealth();
};
