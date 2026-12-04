#pragma once
// Synthetic demonstration only: thresholds are not flight recommendations.
#define MainScaffold UnusedMainTemplate
#include "MainScaffold.h"
#undef MainScaffold
#include <cmath>

class MainScaffold {
public:
    MainOutputs update(const MainInputs& in, float dt) {
        MainOutputs out{};
        out.diagnostic = ino::Error::None;
        const auto& imu = in.sensors.imu;
        const auto& gnss = in.sensors.gnss;
        if (!imu.meta.valid || !imu.accel_mps2[2] || !gnss.meta.valid || !gnss.fix) {
            out.state = state_;
            out.stop_request = ino::Stop::Normal;
            return out;
        }
        const double fz = *imu.accel_mps2[2];
        if (!origin_) origin_ = gnss.position.altitude_m;
        switch (state_) {
        case ino::MissionState::Standby:
            low_ = std::abs(fz) < 2.0 ? low_ + dt : 0.;
            if (low_ >= .08) state_ = ino::MissionState::Descent;
            break;
        case ino::MissionState::Descent:
            if (gnss.position.altitude_m < *origin_ + .15 && std::abs(fz-9.81) < 1.5) {
                stable_ = 0.; state_ = ino::MissionState::LandingCheck;
            }
            break;
        case ino::MissionState::LandingCheck:
            stable_ = (gnss.position.altitude_m < *origin_ + .15 && std::abs(fz-9.81) < 1.5) ? stable_ + dt : 0.;
            if (stable_ >= .8) state_ = ino::MissionState::Separation;
            break;
        case ino::MissionState::Separation:
            if (gnss.meta.source == ino::Source::Gazebo) {
                out.deploy = ino::DeployRequest{{}, 1, 3000, true, true};
                state_ = ino::MissionState::Deployment;
            }
            break;
        case ino::MissionState::Deployment:
            if (in.virtual_deployment_confirmed) state_ = ino::MissionState::NavInit;
            break;
        case ino::MissionState::NavInit:
            if (in.goal && in.goal->wgs84 && in.sensors.attitude.meta.valid)
                state_ = ino::MissionState::Driving;
            break;
        case ino::MissionState::Driving:
            if (!in.goal || !in.goal->wgs84) { out.stop_request = ino::Stop::Normal; break; }
            {
                const double dy = (in.goal->wgs84->latitude_deg - gnss.position.latitude_deg) * 111000.;
                const double dx = (in.goal->wgs84->longitude_deg - gnss.position.longitude_deg) *
                                  111000. * std::cos(gnss.position.latitude_deg * 3.141592653589793 / 180.);
                if (std::hypot(dx, dy) < .12) {
                    state_ = ino::MissionState::Observation;
                    out.stop_request = ino::Stop::Normal;
                } else out.drive = in.makeDriveCommand(.04, 0.);
            }
            break;
        case ino::MissionState::Observation:
            if (in.camera.valid && in.camera.latest.capture_id == 1 &&
                (in.camera.latest.state == ino::EventState::Held ||
                 in.camera.latest.state == ino::EventState::Transferred)) state_ = ino::MissionState::Finished;
            else if (in.camera.valid && in.camera.ready) out.capture = ino::CaptureRequest{{}, 1, 15000, {}};
            break;
        default: break;
        }
        out.state = state_;
        return out;
    }
private:
    ino::MissionState state_{ino::MissionState::Standby};
    std::optional<double> origin_;
    double low_{}, stable_{};
};
