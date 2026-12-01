#pragma once

// Illustrates sensor-only operation in the nominal numerical scenario.
#define MainScaffold UnusedMainTemplate
#include "MainScaffold.h"
#undef MainScaffold

#include <cmath>

class MainScaffold {
public:
    MainOutputs update(const MainInputs& input, float dt) {
        const auto& imu = input.sensors.imu;
        const auto& fz = imu.accel_mps2[2];
        if (imu.meta.valid && fz) {
            switch (state_) {
            case ino::MissionState::Standby:
                elapsed_ = std::abs(*fz) < 2.0 ? elapsed_ + dt : 0.0;
                if (elapsed_ >= 0.12) {
                    state_ = ino::MissionState::Descent;
                    elapsed_ = 0.0;
                }
                break;
            case ino::MissionState::Descent:
                elapsed_ += dt;
                if (elapsed_ >= 1.5 && *fz > 30.0) {
                    state_ = ino::MissionState::LandingCheck;
                    stable_ = 0.0;
                }
                break;
            case ino::MissionState::LandingCheck:
                stable_ = std::abs(*fz - 9.81) < 1.0 ? stable_ + dt : 0.0;
                if (stable_ >= 1.0) state_ = ino::MissionState::Separation;
                break;
            default:
                break;
            }
        } else if (state_ == ino::MissionState::Standby) {
            elapsed_ = 0.0;
        } else if (state_ == ino::MissionState::LandingCheck) {
            stable_ = 0.0;
        }
        MainOutputs out{};
        out.state = state_;
        out.diagnostic = ino::Error::None;
        return out;
    }

private:
    ino::MissionState state_{ino::MissionState::Standby};
    double elapsed_{};
    double stable_{};
};
