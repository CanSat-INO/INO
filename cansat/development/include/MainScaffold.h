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

class MainScaffold {
public:
    MainOutputs update(const MainInputs&, float) {
        // TODO: Implement BASIC navigation, FSM, goal detection and recovery.
        return {};
    }

    ScaffoldResult sampleSensors() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult calibrate() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult assessSensorQuality() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult estimatePose() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult evaluateRelease() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult evaluateLanding() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult manageSeparation() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult manageDeployment() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult stepMission() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult selectMissionMode() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult navigate() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult computeGoalBearing() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult assessStuck() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult recoverMotion() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult handleCan() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult handleTwelite() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult manageCommand() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult manageCapture() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult reconcileTime() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult restoreState() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult saveState() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult logSensors() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult assessHealth() { return ScaffoldResult::NotImplemented; }
};
