#include "MainScaffold.h"
#include "DriveScaffold.h"
#include "CameraScaffold.h"
#include "ino/safety.hpp"
#include <cstdlib>
#include <iostream>
#include <limits>

#define CHECK(condition) do { if (!(condition)) { std::cerr << "line " << __LINE__ << '\n'; return 1; } } while (false)

int main() {
    using namespace ino;
    // Check pristine output defaults independently of the editable controllers.
    const MainOutputs main_defaults;
    const DriveOutputs drive_defaults;
    const CameraOutputs camera_defaults;
    CHECK(main_defaults.diagnostic == Error::NotImplemented);
    CHECK(!main_defaults.drive.enable && !main_defaults.capture && !main_defaults.deploy);
    CHECK(drive_defaults.diagnostic == Error::NotImplemented);
    CHECK(!drive_defaults.motor_pwm && !drive_defaults.simulated_twist);
    CHECK(camera_defaults.diagnostic == Error::NotImplemented);
    CHECK(camera_defaults.result.state == EventState::Pending);
    CHECK(wrapAngleRad(pi) == -pi);
    CHECK(wrapAngleRad(-pi) == -pi);
    CHECK(std::abs(radToDeg(degToRad(90)) - 90) < 1e-12);
    CHECK(headingToEnuYaw(pi / 2) == 0);
    const auto east = toLocalEnu({0, -179.999, 0}, {0, 179.999, 0});
    CHECK(east && std::abs((*east)[0] - 222.639) < 0.01);
    const auto north = toLocalEnu({0.001, 0, 0}, {0, 0, 0});
    CHECK(north && std::abs((*north)[1] - 110.574) < 0.01);
    CHECK(!toLocalEnu({91, 0, 0}, {}));
    CHECK(!isFresh({ClockDomain::Simulation, 1}, {ClockDomain::Monotonic, 2}, 3));

    const auto stamp = [](std::int64_t ms) { return Stamp{ClockDomain::Monotonic, ms * 1000000}; };
    const VelocityLimits limits{0.2, 0.5};
    DrivePermit permit{true, true, true};
    DriveGate gate;
    DriveCommand cmd{{protocol_version, {1, 2, 3}, 1, stamp(100)}, 1, 0.1, 0, 300, true};
    gate.begin({1, 2, 3}, stamp(90), false);
    CHECK(!gate.accept(cmd, stamp(110), permit, limits));
    gate.begin({1, 2, 4}, stamp(110), true);
    CHECK(!gate.accept(cmd, stamp(111), permit, limits));
    cmd.header.session.receiver_boot_id = 4;
    CHECK(!gate.accept(cmd, stamp(111), permit, limits)); // old unseen command
    cmd.header.stamp = stamp(112);
    CHECK(!gate.accept(cmd, stamp(113), permit, {})); // missing settings
    CHECK(gate.accept(cmd, stamp(113), permit, limits));
    CHECK(gate.output(stamp(411), permit));
    CHECK(!gate.output(stamp(412), permit));
    CHECK(!gate.accept(cmd, stamp(413), permit, limits));
    cmd.header.stamp = stamp(413);
    cmd.header.sequence = cmd.command_id = 2;
    cmd.angular_radps = std::numeric_limits<double>::infinity();
    CHECK(!gate.accept(cmd, stamp(414), permit, limits));
    cmd.angular_radps = 0;
    CHECK(gate.accept(cmd, stamp(415), permit, limits));
    CHECK(!gate.output(stamp(414), permit));
    gate.begin({1, 2, 5}, stamp(500), true);
    CHECK(gate.rearm(permit, false));
    cmd.header.session.receiver_boot_id = 5;
    cmd.header.stamp = stamp(501);
    CHECK(gate.accept(cmd, stamp(502), permit, limits));
    permit.emergency = true;
    CHECK(!gate.output(stamp(503), permit));
    permit.emergency = false;
    CHECK(!gate.rearm(permit, false));
    CHECK(gate.rearm(permit, true));
    CHECK(!gate.accept(cmd, stamp(504), permit, limits));
    cmd.header.sequence = cmd.command_id = 3;
    cmd.header.stamp = stamp(505);
    permit.landing_confirmed = false;
    CHECK(!gate.accept(cmd, stamp(506), permit, limits));
    CHECK(!gate.output(stamp(507), permit));
    permit.landing_confirmed = true;
    CHECK(!gate.accept(cmd, stamp(508), permit, limits));
    CHECK(gate.rearm(permit, false));
    gate.finish();
    CHECK(!gate.rearm(permit, true));
}
