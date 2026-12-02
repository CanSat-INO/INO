#pragma once

#define MainScaffold UnusedMainTemplate
#include "MainScaffold.h"
#undef MainScaffold

class MainScaffold {
public:
    MainOutputs update(const MainInputs& in, float) {
        MainOutputs out{};
        out.state = ino::MissionState::Standby;
        out.diagnostic = in.sensors.imu.meta.valid ? ino::Error::None : ino::Error::SensorTimeout;
        return out;
    }
};
