// Host-only worker. One controller instance per role and one output per tick.
#include "MainScaffold.h"
#include "CameraScaffold.h"
#include "DriveScaffold.h"
#include "ino/safety.hpp"

#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <utility>

namespace {
struct BenchImage : ino::ImageResource {
    explicit BenchImage(std::string path) : path(std::move(path)) {}
    std::string path;
};

std::string decodePath(const std::string& hex) {
    if (hex.size() % 2 || hex.find_first_not_of("0123456789abcdef") != std::string::npos)
        return {};
    std::string path;
    for (std::size_t i = 0; i < hex.size(); i += 2)
        path += static_cast<char>(std::stoi(hex.substr(i, 2), nullptr, 16));
    return path;
}

class Worker {
public:
    Worker(std::string role, bool example) : role_(std::move(role)), example_(example) {}

    void tick(std::istream& in) {
        std::int64_t now_ns{};
        std::string event;
        if (!(in >> now_ns >> event) || now_ns < 0) return;
        const ino::Stamp now{ino::ClockDomain::Monotonic, now_ns};
        if (event == "reset" || (previous_ && now_ns <= *previous_)) {
            gate_.invalidate();
            main_ = {};
            drive_ = {};
            camera_ = {};
            main_inputs_ = {};
            previous_ = now_ns;
            return;
        }
        const float dt = previous_ ? (now_ns - *previous_) / 1.0e9f : 0.05f;
        previous_ = now_ns;
        if (dt > 0.3f) {
            gate_.invalidate();
            return;
        }
        if (role_ == "main") mainTick(in, event, now, dt);
        if (role_ == "drive") driveTick(in, event, now, dt);
        if (role_ == "camera") cameraTick(in, event, now, dt);
    }

private:
    void mainTick(std::istream& in, const std::string& event, ino::Stamp now, float dt) {
        if (event == "sensors") {
            std::int64_t stamp{}, received{};
            int deployed{};
            ino::Vec3 acceleration{}, gyro{};
            bool parsed = static_cast<bool>(in >> stamp >> received >> deployed);
            for (double& value : acceleration) parsed = parsed && static_cast<bool>(in >> value);
            for (double& value : gyro) parsed = parsed && static_cast<bool>(in >> value);
            auto& imu = main_inputs_.sensors.imu;
            imu = {};
            if (parsed && stamp >= 0) {
                imu.meta = {ino::Source::Gazebo, ino::Calibration::Unknown,
                            {ino::ClockDomain::Simulation, stamp}, received, 0, true, {}};
                imu.frame = "bench_imu";
                for (std::size_t i = 0; i < 3; ++i) {
                    imu.accel_mps2[i] = acceleration[i];
                    imu.gyro_radps[i] = gyro[i];
                }
            }
            auto& sensors = main_inputs_.sensors;
            sensors.attitude = {};
            sensors.gnss = {};
            int has_attitude{}, has_geo{};
            if (parsed && in >> has_attitude && has_attitude == 1) {
                auto& q = sensors.attitude.quaternion_xyzw;
                if (in >> q[0] >> q[1] >> q[2] >> q[3]) {
                    const double norm = std::hypot(std::hypot(q[0], q[1]), std::hypot(q[2], q[3]));
                    if (std::isfinite(norm) && norm > 0) {
                        for (double& value : q) value /= norm;
                        sensors.attitude.meta = imu.meta;
                        sensors.attitude.frame = imu.frame;
                        sensors.attitude.method = "simulation IMU orientation";
                        sensors.attitude.yaw_rad = std::atan2(2 * (q[3]*q[2] + q[0]*q[1]),
                                                             1 - 2 * (q[1]*q[1] + q[2]*q[2]));
                    }
                }
            }
            auto& geo = sensors.gnss.position;
            if (parsed && in >> has_geo && has_geo == 1 &&
                in >> geo.latitude_deg >> geo.longitude_deg >> geo.altitude_m &&
                ino::validGeographic(geo)) {
                sensors.gnss.meta.source = ino::Source::ManualFixture;
                sensors.gnss.meta.valid = true;
                sensors.gnss.fix = true;
            }
            int release{}, landing{}, has_goal{};
            main_inputs_.goal.reset();
            if (in >> release >> landing >> has_goal && has_goal == 1) {
                ino::Geographic goal;
                if (in >> goal.latitude_deg >> goal.longitude_deg >> goal.altitude_m &&
                    ino::validGeographic(goal)) {
                    ino::GoalPosition position;
                    position.id = 1;
                    position.wgs84 = goal;
                    main_inputs_.goal = position;
                }
            }
            main_inputs_.virtual_release_confirmed = release == 1;
            main_inputs_.virtual_landing_confirmed = landing == 1;
            main_inputs_.virtual_deployment_confirmed = parsed && deployed == 1;
        }
        main_inputs_.now = now;
        auto& meta = main_inputs_.sensors.imu.meta;
        meta.valid = meta.valid && meta.received_monotonic_ns &&
                     ino::isFresh({ino::ClockDomain::Monotonic, *meta.received_monotonic_ns},
                                  now, 750000000);
        main_inputs_.sensors.attitude.meta.valid &= meta.valid;
        main_inputs_.sensors.gnss.meta.valid &= meta.valid;
        const auto out = main_.update(main_inputs_, dt);
        mission_finished_ |= out.state == ino::MissionState::Finished;
        if (example_ && meta.valid && !captured_) {
            captured_ = true;
            std::cout << "capture 1";
        } else if (out.diagnostic == ino::Error::None && out.deploy && !deploy_sent_ &&
                   out.deploy->request_id && out.deploy->release_confirmed && out.deploy->landing_confirmed &&
                   main_inputs_.virtual_release_confirmed && main_inputs_.virtual_landing_confirmed &&
                   !main_inputs_.virtual_deployment_confirmed) {
            deploy_sent_ = true;
            std::cout << "deploy";
        } else if (out.diagnostic == ino::Error::None && meta.valid &&
                   main_inputs_.virtual_release_confirmed && main_inputs_.virtual_landing_confirmed &&
                   main_inputs_.virtual_deployment_confirmed &&
                   !mission_finished_ && out.state != ino::MissionState::SafeStop &&
                   main_inputs_.sensors.gnss.meta.valid && main_inputs_.sensors.attitude.meta.valid &&
                   out.drive.enable && limits_.allows(out.drive.linear_mps, out.drive.angular_radps)) {
            std::cout << "drive " << out.drive.linear_mps << ' ' << out.drive.angular_radps;
        } else if (!example_ && out.diagnostic == ino::Error::NotImplemented && event == "sensors") {
            std::cout << "status NotImplemented";
        }
    }

    void driveTick(std::istream& in, const std::string& event, ino::Stamp now, float dt) {
        const ino::DrivePermit permit{true, true, true, false, false, ino::Mode::Basic};
        std::uint64_t request_id{};
        ino::EncoderData encoder;
        if (event == "drive") {
            std::uint64_t boot{}, receiver{};
            std::int64_t started{}, stamp{}, encoder_stamp{};
            double linear{}, angular{}, odometry{};
            if (!(in >> boot >> receiver >> started >> stamp >> request_id >> linear >> angular
                     >> encoder_stamp >> odometry)) {
                gate_.invalidate();
                return;
            }
            if (boot != boot_ || receiver != receiver_) {
                boot_ = boot;
                receiver_ = receiver;
                gate_.begin({1, boot, receiver}, {ino::ClockDomain::Monotonic, started}, true);
            }
            if (encoder_stamp >= 0 && std::isfinite(odometry)) {
                encoder.meta.source = ino::Source::Gazebo;
                encoder.meta.valid = true;
                encoder.meta.stamp = {ino::ClockDomain::Simulation, encoder_stamp};
                encoder.odometry_mps = odometry;
            }
            gate_.accept({{ino::protocol_version, {1, boot, receiver}, request_id,
                          {ino::ClockDomain::Monotonic, stamp}},
                         request_id, linear, angular, 250, true}, now, permit, limits_);
        }
        const auto command = gate_.output(now, permit);
        const auto out = drive_.update({command, encoder, {}, now}, dt);
        if (!command || event != "drive" || command->command_id != request_id) return;
        auto twist = out.diagnostic == ino::Error::None ? out.simulated_twist : std::nullopt;
        if (example_) twist = std::array<double, 2>{command->linear_mps, command->angular_radps};
        if (twist && limits_.allows((*twist)[0], (*twist)[1]))
            std::cout << "motor " << request_id << ' ' << (*twist)[0] << ' ' << (*twist)[1];
        else if (out.diagnostic == ino::Error::NotImplemented)
            std::cout << "status NotImplemented";
    }

    void cameraTick(std::istream& in, const std::string& event, ino::Stamp now, float dt) {
        CameraInputs inputs;
        inputs.now = now;
        std::uint64_t id{};
        std::string left, right;
        if (event == "capture" && in >> id >> left >> right && id > last_capture_) {
            last_capture_ = id;
            inputs.request = ino::CaptureRequest{{}, id, 0, {}};
            const auto l = decodePath(left), r = decodePath(right);
            if (!l.empty() && !r.empty() && l != r) {
                inputs.pair.emplace();
                auto& pair = *inputs.pair;
                pair[0].metadata.capture_id = pair[1].metadata.capture_id = id;
                pair[1].metadata.side = ino::ImageSide::Right;
                pair[0].resource = std::make_shared<BenchImage>(l);
                pair[1].resource = std::make_shared<BenchImage>(r);
                if (example_ && std::ifstream(l, std::ios::binary) && std::ifstream(r, std::ios::binary)) {
                    std::cout << "image_retained " << id;
                    return;
                }
            }
        }
        const auto out = camera_.update(inputs, dt);
        if (inputs.pair && out.diagnostic == ino::Error::None &&
            out.result.state == ino::EventState::Held && out.result.capture_id == id)
            std::cout << "image_retained " << id;
        else if (inputs.request && out.diagnostic == ino::Error::NotImplemented)
            std::cout << "status NotImplemented";
    }

    std::string role_;
    bool example_, captured_{}, deploy_sent_{}, mission_finished_{};
    std::optional<std::int64_t> previous_;
    std::uint64_t boot_{}, receiver_{}, last_capture_{};
    const ino::VelocityLimits limits_{0.2, 0.5};
    ino::DriveGate gate_;
    MainScaffold main_;
    MainInputs main_inputs_;
    DriveScaffold drive_;
    CameraScaffold camera_;
};
}

int main(int argc, char** argv) {
    if (argc != 3) return 2;
    const std::string role = argv[1], mode = argv[2];
    if ((role != "main" && role != "drive" && role != "camera") ||
        (mode != "template" && mode != "example")) return 2;
    Worker worker(role, mode == "example");
    std::cout << std::setprecision(17);
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream input(line);
        worker.tick(input);
        std::cout << std::endl;
    }
}
