// Host-only worker. One controller instance per role and one output per tick.
#include "../../tools/sim_trials/controllers/numerical_main.hpp"
#include "CameraScaffold.h"
#include "DriveScaffold.h"
#include "ino/safety.hpp"

#include <algorithm>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <utility>

namespace {
struct BenchImage : ino::ImageResource {
    explicit BenchImage(std::string path) : path(std::move(path)) {}
    std::optional<std::vector<std::uint8_t>> readEncoded() const override {
        constexpr std::size_t max_bytes = 16 * 1024 * 1024;
        std::ifstream file(path, std::ios::binary | std::ios::ate);
        if (!file || file.tellg() <= 0 || file.tellg() > static_cast<std::streamoff>(max_bytes))
            return std::nullopt;
        std::vector<std::uint8_t> bytes(static_cast<std::size_t>(file.tellg()));
        file.seekg(0);
        if (!file.read(reinterpret_cast<char*>(bytes.data()), bytes.size())) return std::nullopt;
        return bytes;
    }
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

ino::EventState eventState(const std::string& state) {
    if (state == "accepted") return ino::EventState::Accepted;
    if (state == "acquired") return ino::EventState::Acquired;
    if (state == "held") return ino::EventState::Held;
    if (state == "transferred") return ino::EventState::Transferred;
    if (state == "failed") return ino::EventState::Failed;
    return ino::EventState::Pending;
}

std::optional<ino::CameraStatus> decodeCameraStatus(std::istream& in) {
    ino::CameraStatus status;
    std::string state;
    std::uint32_t slots{};
    if (!(in >> status.latest.capture_id >> state >> slots >> status.ready >> status.station_received))
        return std::nullopt;
    status.latest.state = eventState(state);
    status.free_slots = slots;
    status.valid = true;
    if (status.latest.state == ino::EventState::Failed)
        status.latest.error = ino::Error::CaptureFailed;
    return status;
}

class Worker {
public:
    Worker(std::string role, const std::string& mode)
        : role_(std::move(role)), example_(mode == "example" || mode == "combined-example"), combined_(mode == "combined-example"), hybrid_(mode == "hybrid") {}

    void tick(std::istream& in) {
        std::int64_t now_ns{};
        std::string event;
        if (!(in >> now_ns >> event) || now_ns < 0) return;
        const ino::Stamp now{ino::ClockDomain::Monotonic, now_ns};
        if (hybrid_ && event == "hold") {
            gate_.invalidate();
            main_gate_.invalidate();
            previous_ = now_ns;
            return;
        }
        if (event == "reset" || event == "new_bench" || (previous_ && now_ns <= *previous_)) {
            if (event == "new_bench" && role_ == "camera") last_capture_ = 0;
            gate_.invalidate();
            main_ = {};
            drive_ = {};
            camera_ = {};
            main_inputs_ = {};
            camera_status_ = {};
            encoder_ = {};
            settings_ = {};
            main_gate_.invalidate();
            previous_ = now_ns;
            previous_sim_.reset();
            hybrid_release_ = hybrid_landing_ = false;
            hybrid_state_ = -1;
            ++controller_generation_;
            return;
        }
        const float dt = previous_ ? (now_ns - *previous_) / 1.0e9f : 0.05f;
        previous_ = now_ns;
        if (dt > 0.3f) {
            gate_.invalidate();
            return;
        }
        if (role_ == "main") {
            mainTick(in, event, now, dt);
            if (hybrid_ && hybrid_state_ >= 0) std::cout << " | state " << hybrid_state_ << " generation " << controller_generation_;
        }
        if (role_ == "drive") driveTick(in, event, now, dt);
        if (role_ == "camera") cameraTick(in, event, now, dt);
    }

private:
    void mainTick(std::istream& in, const std::string& event, ino::Stamp now, float dt) {
        if (hybrid_ && event != "sensors") return;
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
            std::uint64_t sender{}, receiver{};
            std::int64_t started{}, gnss_stamp{}, gnss_received{};
            int gnss_source{};
            if (in >> sender >> receiver >> started >> bench_capture_id_ >> gnss_source >> gnss_stamp >> gnss_received) {
                if (receiver != main_bench_boot_) {
                    main_gate_.begin({1, sender, receiver}, {ino::ClockDomain::Monotonic, started}, true);
                    main_bench_boot_ = receiver;
                    deploy_sent_ = false;
                    main_sequence_ = 0;
                    sent_main_sequence_ = 0;
                }
                main_inputs_.drive_session = {1, sender, receiver};
                if (sensors.gnss.meta.valid && (gnss_source == 2 || gnss_source == 3)) {
                    sensors.gnss.meta.source = gnss_source == 2 ? ino::Source::Gazebo : ino::Source::ManualFixture;
                    sensors.gnss.meta.stamp = {ino::ClockDomain::Simulation, gnss_stamp};
                    sensors.gnss.meta.received_monotonic_ns = gnss_received;
                }
                readStatus(in, now);
                sensors.barometer = {};
                std::string extension;
                int numerical_imu{}, has_pressure{};
                if (in >> extension && extension == "hybrid" && in >> numerical_imu >> has_pressure) {
                    if (numerical_imu == 1 && imu.meta.valid) {
                        imu.meta.source = ino::Source::ManualFixture;
                        sensors.attitude.meta.source = ino::Source::ManualFixture;
                    }
                    if (has_pressure == 1) {
                        std::int64_t pressure_stamp{}, pressure_received{};
                        double pressure{};
                        if (in >> pressure_stamp >> pressure_received >> pressure &&
                            pressure_stamp >= 0 && pressure_received > 0 &&
                            std::isfinite(pressure) && pressure > 0 &&
                            ino::isFresh({ino::ClockDomain::Monotonic, pressure_received}, now, 750000000)) {
                            sensors.barometer.meta = {ino::Source::ManualFixture, ino::Calibration::Raw,
                                {ino::ClockDomain::Simulation, pressure_stamp}, pressure_received, 0, true, {}};
                            sensors.barometer.pressure_pa = pressure;
                        }
                    }
                    if (hybrid_) {
                        std::int64_t sim_ns{};
                        if (!(in >> sim_ns) || sim_ns < 0 || (previous_sim_ && sim_ns <= *previous_sim_)) return;
                        dt = previous_sim_ ? (sim_ns - *previous_sim_) / 1.0e9f : .02f;
                        previous_sim_ = sim_ns;
                        if (!(dt > 0.f) || dt > .3f) { main_gate_.invalidate(); return; }
                    }
                } else if (hybrid_) return;
            } else if (hybrid_) return;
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
        auto& gnss = main_inputs_.sensors.gnss.meta;
        if (gnss.source == ino::Source::Gazebo || (gnss.source == ino::Source::ManualFixture && gnss.received_monotonic_ns))
            gnss.valid &= gnss.stamp.ns >= 0 && gnss.received_monotonic_ns &&
                ino::isFresh({ino::ClockDomain::Monotonic, *gnss.received_monotonic_ns}, now, 750000000);
        auto& drive_status = main_inputs_.drive;
        drive_status.valid &= drive_status.received_monotonic_ns &&
            ino::isFresh({ino::ClockDomain::Monotonic, *drive_status.received_monotonic_ns}, now, 350000000);
        if (!drive_status.valid) drive_status = {};
        if (main_inputs_.camera.valid && !ino::isFresh(camera_status_at_, now, 750000000))
            main_inputs_.camera = {};
        main_inputs_.next_drive_sequence = main_sequence_ + 1;
        auto out = example_ ? MainOutputs{} : main_.update(main_inputs_, dt);
        if (combined_) {
            out.diagnostic = ino::Error::None;
            out.state = ino::MissionState::Driving;
            if (!main_inputs_.virtual_deployment_confirmed) {
                out.deploy = ino::DeployRequest{{}, 1, 300, true, true};
            } else {
                if (main_inputs_.drive.valid && main_inputs_.drive.commanded_linear_mps == 0.06 &&
                    !demo_ack_at_) demo_ack_at_ = now.ns;
                if ((demo_ack_at_ && now.ns - *demo_ack_at_ >= 2000000000) ||
                    (demo_first_request_at_ && now.ns - *demo_first_request_at_ >= 5000000000)) {
                    out.stop_request = ino::Stop::Normal;
                } else {
                    out.drive = main_inputs_.makeDriveCommand(0.06, 0);
                }
            }
        }
        if (hybrid_) {
            hybrid_state_ = static_cast<int>(out.state);
            if (out.state == ino::MissionState::Descent) hybrid_release_ = true;
            if (hybrid_release_ && out.state == ino::MissionState::Separation) hybrid_landing_ = true;
        }
        mission_finished_ |= out.state == ino::MissionState::Finished;
        const ino::DrivePermit permit{hybrid_ ? hybrid_release_ : main_inputs_.virtual_release_confirmed,
            hybrid_ ? hybrid_landing_ : main_inputs_.virtual_landing_confirmed, main_inputs_.virtual_deployment_confirmed,
            false, false, main_inputs_.mode};
        const bool explicit_stop = out.stop_request.has_value() || mission_finished_ ||
                                   out.state == ino::MissionState::SafeStop;
        if ((out.stop_request && *out.stop_request != ino::Stop::Normal) ||
            out.state == ino::MissionState::SafeStop || mission_finished_)
            main_stop_latched_ = true;
        const auto& cmd = out.drive;
        const bool can_drive = !explicit_stop && !main_stop_latched_ && out.diagnostic == ino::Error::None &&
            out.state == ino::MissionState::Driving && meta.valid && gnss.valid &&
            main_inputs_.sensors.attitude.meta.valid && permit.ready() &&
            cmd.enable && cmd.command_id == cmd.header.sequence && cmd.header.sequence > sent_main_sequence_;
        if (can_drive && main_gate_.accept(cmd, now, permit, limits_)) {
            main_active_ = true;
            if (combined_ && !demo_first_request_at_) demo_first_request_at_ = now.ns;
            main_sequence_ = std::max(main_sequence_, cmd.header.sequence);
            emitMain("drive", cmd);
            std::cout << ' ' << cmd.linear_mps << ' ' << cmd.angular_radps;
        } else if (main_active_ || (explicit_stop && !stop_sent_)) {
            main_gate_.invalidate();
            main_active_ = false;
            stop_sent_ = explicit_stop;
            const auto stop = main_inputs_.makeDriveCommand(0, 0);
            if (stop.header.session.receiver_boot_id) {
                emitMain("stop", stop);
                if (mission_finished_) std::cout << " finished";
                else if (out.stop_request == ino::Stop::Emergency) std::cout << " emergency";
                else if (main_stop_latched_) std::cout << " safe";
                else if (!explicit_stop && (!meta.valid || !gnss.valid ||
                         !main_inputs_.sensors.attitude.meta.valid)) std::cout << " input_lost";
                else std::cout << " normal";
            }
        } else if (!combined_ && example_ && meta.valid && !captured_) {
            captured_ = true;
            std::cout << "capture " << bench_capture_id_ + 1;
        } else if (out.diagnostic == ino::Error::None && out.deploy && !deploy_sent_ &&
                   out.deploy->request_id && out.deploy->timeout_ms &&
                   out.deploy->release_confirmed && out.deploy->landing_confirmed &&
                   permit.release_confirmed && permit.landing_confirmed && !explicit_stop &&
                   !main_inputs_.virtual_deployment_confirmed && main_inputs_.drive_session.receiver_boot_id) {
            deploy_sent_ = true;
            emitMain("deploy", main_inputs_.makeDriveCommand(0, 0,
                     std::min(out.deploy->timeout_ms, ino::command_lifetime_ms)));
            std::cout << ' ' << out.deploy->request_id;
            if (hybrid_) std::cout << ' ' << out.deploy->timeout_ms;
        } else if (out.diagnostic == ino::Error::None && out.capture && !explicit_stop &&
                   out.capture->timeout_ms > 0 && out.capture->timeout_ms <= 15000 &&
                   out.capture->capture_id > std::max(last_capture_, bench_capture_id_)) {
            last_capture_ = out.capture->capture_id;
            std::cout << "capture " << last_capture_ << ' ' << out.capture->timeout_ms;
        } else if (!example_ && out.diagnostic != ino::Error::None && event == "sensors") {
            std::cout << "status " << (out.diagnostic == ino::Error::NotImplemented ?
                                       "NotImplemented" : "controller fault");
        }
        if (!explicit_stop) stop_sent_ = false;
    }

    void emitMain(const char* action, const ino::DriveCommand& cmd) {
        const auto& h = cmd.header;
        main_sequence_ = sent_main_sequence_ = h.sequence;
        std::cout << action << ' ' << h.version << ' ' << h.session.mission_id << ' '
                  << h.session.sender_boot_id << ' ' << h.session.receiver_boot_id << ' '
                  << h.sequence << ' ' << h.stamp.ns << ' ' << cmd.valid_for_ms;
    }

    void readStatus(std::istream& in, ino::Stamp now) {
        auto& drive = main_inputs_.drive;
        auto& camera = main_inputs_.camera;
        drive = {};
        camera = {};
        int present{};
        if (in >> present && present == 1) {
            std::int64_t received{};
            double linear{}, angular{};
            if (!(in >> received >> linear >> angular)) return;
            drive.received_monotonic_ns = received;
            drive.commanded_linear_mps = linear;
            drive.commanded_angular_radps = angular;
            drive.valid = true;
        }
        if (in >> present && present == 1) {
            if (const auto status = decodeCameraStatus(in)) {
                camera = *status;
                camera_status_at_ = now;
            }
        }
    }

    void readDriveInputs(std::istream& in) {
        std::int64_t stamp{}, received{};
        double odometry{};
        if (!(in >> stamp >> odometry)) return;
        encoder_ = {};
        if (in >> received && stamp >= 0) {
            encoder_.meta = {ino::Source::Gazebo, ino::Calibration::Unknown,
                             {ino::ClockDomain::Simulation, stamp}, received, 0, true, {}};
            encoder_.odometry_mps = odometry;
        }
        double width{}, linear_limit{}, angular_limit{}, radius{};
        if (!(in >> width >> linear_limit >> angular_limit >> radius)) return;
        settings_ = {};
        if (std::isfinite(width) && width > 0) settings_.track_width_m = width;
        if (std::isfinite(linear_limit) && linear_limit > 0) settings_.max_linear_mps = linear_limit;
        if (std::isfinite(angular_limit) && angular_limit > 0) settings_.max_angular_radps = angular_limit;
        if (std::isfinite(radius) && radius > 0) settings_.simulated_odometry_radius_m = radius;
        for (auto& track : encoder_.simulated_tracks) {
            int present{};
            if (!(in >> present)) return;
            if (!present) continue;
            ino::TrackOdometry sample;
            if (!(in >> stamp >> received >> sample.belt_mps >> sample.integrated_belt_m)) return;
            sample.meta = {ino::Source::Gazebo, ino::Calibration::Unknown,
                           {ino::ClockDomain::Simulation, stamp}, received, 0, true, {}};
            if (settings_.simulated_odometry_radius_m)
                sample.equivalent_radps = sample.belt_mps / *settings_.simulated_odometry_radius_m;
            track = sample;
        }
    }

    void driveTick(std::istream& in, const std::string& event, ino::Stamp now, float dt) {
        const ino::DrivePermit permit{true, true, true, false, false, ino::Mode::Basic};
        std::uint64_t request_id{};
        auto& encoder = encoder_;
        if (event == "settings") readDriveInputs(in);
        if (event == "drive") {
            std::uint64_t boot{}, receiver{};
            std::int64_t started{}, stamp{};
            double linear{}, angular{};
            if (!(in >> boot >> receiver >> started >> stamp >> request_id >> linear >> angular)) {
                gate_.invalidate();
                return;
            }
            if (boot != boot_ || receiver != receiver_) {
                boot_ = boot;
                receiver_ = receiver;
                gate_.begin({1, boot, receiver}, {ino::ClockDomain::Monotonic, started}, true);
            }
            readDriveInputs(in);
            gate_.accept({{ino::protocol_version, {1, boot, receiver}, request_id,
                          {ino::ClockDomain::Monotonic, stamp}},
                         request_id, linear, angular, 250, true}, now, permit, limits_);
        }
        const auto command = gate_.output(now, permit);
        encoder.meta.valid &= encoder.meta.received_monotonic_ns &&
            ino::isFresh({ino::ClockDomain::Monotonic, *encoder.meta.received_monotonic_ns}, now, 350000000);
        for (auto& track : encoder.simulated_tracks) {
            if (track && (!track->meta.received_monotonic_ns ||
                !ino::isFresh({ino::ClockDomain::Monotonic, *track->meta.received_monotonic_ns},
                              now, 350000000))) track.reset();
        }
        const auto out = example_ ? DriveOutputs{} : drive_.update({command, encoder, settings_, now}, dt);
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
        if (event == "camera_status") {
            if (const auto status = decodeCameraStatus(in)) {
                camera_status_ = *status;
                camera_status_at_ = now;
            }
        } else if (event == "capture" && in >> id && id >= last_capture_) {
            std::int64_t stamp{};
            std::uint32_t slots{};
            std::array<ino::ImageHandle, 2> pair;
            if (in >> stamp >> slots) {
                bool valid = true;
                for (std::size_t index = 0; index < pair.size(); ++index) {
                    auto& image = pair[index];
                    auto& meta = image.metadata;
                    std::string path;
                    if (!(in >> path >> meta.width >> meta.height >> meta.size_bytes)) {
                        valid = false;
                        break;
                    }
                    path = decodePath(path);
                    valid &= !path.empty() && meta.width && meta.height && meta.size_bytes;
                    meta.capture_id = meta.pair_id = id;
                    meta.side = index == 0 ? ino::ImageSide::Left : ino::ImageSide::Right;
                    meta.acquired_at = {ino::ClockDomain::Simulation, stamp};
                    meta.format = "png";
                    image.resource = std::make_shared<BenchImage>(path);
                }
                if (valid) {
                    inputs.pair = std::move(pair);
                    last_capture_ = id;
                    camera_status_.latest = {id, ino::EventState::Acquired, ino::Error::None};
                    camera_status_.free_slots = slots;
                }
            }
        } else if ((event == "capture_request" || event == "capture_failed" || event == "image_received") &&
                   in >> id && id >= last_capture_) {
            if (event == "capture_request" && id == last_capture_) return;
            last_capture_ = id;
            if (event == "capture_request") {
                inputs.request = ino::CaptureRequest{{}, id, 15000, {}};
                camera_status_.latest = {id, ino::EventState::Accepted, ino::Error::None};
                camera_status_.station_received = false;
            } else if (event == "capture_failed") {
                camera_status_.latest = {id, ino::EventState::Failed, ino::Error::CaptureFailed};
            } else {
                camera_status_.latest = {id, ino::EventState::Transferred, ino::Error::None};
                camera_status_.station_received = true;
            }
        }
        if (event != "idle" && event != "camera_status") {
            camera_status_.valid = camera_status_.latest.capture_id != 0;
            camera_status_at_ = now;
        }
        if (!ino::isFresh(camera_status_at_, now, 750000000)) camera_status_.valid = false;
        inputs.status = camera_status_.valid ? camera_status_ : ino::CameraStatus{};
        if (example_) {
            if (inputs.pair && (*inputs.pair)[0].resource->readEncoded() &&
                (*inputs.pair)[1].resource->readEncoded()) {
                camera_status_.latest.state = ino::EventState::Held;
                std::cout << "image_retained " << id;
            }
            return;
        }
        const auto out = camera_.update(inputs, dt);
        if (inputs.pair && out.diagnostic == ino::Error::None &&
            out.result.state == ino::EventState::Held && out.result.capture_id == id) {
            camera_status_.latest.state = ino::EventState::Held;
            std::cout << "image_retained " << id;
        } else if (inputs.pair && out.result.state == ino::EventState::Failed &&
                   out.result.capture_id == id) {
            std::cout << "capture_failed " << id;
        } else if ((inputs.request || inputs.pair) && out.diagnostic == ino::Error::NotImplemented)
            std::cout << "status NotImplemented";
    }

    std::string role_;
    bool example_, combined_, captured_{}, deploy_sent_{}, mission_finished_{};
    bool main_active_{}, main_stop_latched_{}, stop_sent_{};
    std::uint64_t main_bench_boot_{}, main_sequence_{}, sent_main_sequence_{}, bench_capture_id_{};
    std::optional<std::int64_t> demo_first_request_at_, demo_ack_at_;
    ino::DriveGate main_gate_;
    ino::CameraStatus camera_status_;
    ino::Stamp camera_status_at_;
    ino::DriveSettings settings_;
    ino::EncoderData encoder_;
    std::optional<std::int64_t> previous_;
    std::uint64_t boot_{}, receiver_{}, last_capture_{};
    const ino::VelocityLimits limits_{0.2, 0.5};
    ino::DriveGate gate_;
    bool hybrid_{};
    bool hybrid_release_{}, hybrid_landing_{};
    int hybrid_state_{-1};
    std::uint64_t controller_generation_{};
    std::optional<std::int64_t> previous_sim_;
    MainScaffold main_;
    MainInputs main_inputs_;
    DriveScaffold drive_;
    CameraScaffold camera_;
};
}

int main(int argc, char** argv) {
    if (argc == 2 && std::string(argv[1]) == "numerical-main") return ino_trial::runMain();
    if (argc != 3) return 2;
    const std::string role = argv[1], mode = argv[2];
    if ((role != "main" && role != "drive" && role != "camera") ||
        (mode != "template" && mode != "example" && mode != "combined-example" && mode != "hybrid")) return 2;
    Worker worker(role, mode);
    std::cout << std::setprecision(17);
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream input(line);
        worker.tick(input);
        std::cout << std::endl;
    }
}
