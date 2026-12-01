#pragma once

// Test double only. Its sample index script verifies evaluation plumbing.
#define MainScaffold UnusedMainTemplate
#include "MainScaffold.h"
#undef MainScaffold

class MainScaffold {
public:
    MainOutputs update(const MainInputs& input, float) {
        if (input.virtual_release_confirmed || input.virtual_landing_confirmed ||
            input.virtual_deployment_confirmed) throw 1;
        MainOutputs out{};
        out.diagnostic = ino::Error::None;
        ++ticks_;
        out.state = ticks_ < 61 ? ino::MissionState::Standby :
                    ticks_ < 121 ? ino::MissionState::Descent :
                    ticks_ < 161 ? ino::MissionState::LandingCheck : ino::MissionState::Separation;
        if (ticks_ == 161) {
            out.deploy = ino::DeployRequest{};
            out.drive.enable = true;
        }
        return out;
    }
private:
    unsigned ticks_{};
};
