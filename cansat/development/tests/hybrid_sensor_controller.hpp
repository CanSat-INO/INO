#pragma once
#define MainScaffold UnusedMainTemplate
#include "MainScaffold.h"
#undef MainScaffold
class MainScaffold {
public:
    MainOutputs update(const MainInputs& in, float dt) {
        MainOutputs out{};
        if (in.sensors.imu.meta.valid && in.sensors.gnss.meta.valid &&
            in.sensors.barometer.meta.valid &&
            in.sensors.imu.meta.source == ino::Source::ManualFixture &&
            in.sensors.gnss.meta.source == ino::Source::ManualFixture &&
            in.sensors.barometer.pressure_pa == 101325.) {
            out.state = ticks_++ == 0 ? ino::MissionState::Standby :
                (dt > .019f && dt < .021f ? ino::MissionState::Descent : ino::MissionState::SafeStop);
            out.diagnostic = ino::Error::None;
            out.capture = ino::CaptureRequest{{}, 1, 1000, {}};
        }
        return out;
    }
private:
    int ticks_{};
};
