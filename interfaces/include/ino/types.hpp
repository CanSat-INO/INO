#pragma once

#include <array>
#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <vector>

namespace ino {
enum class ClockDomain { Unknown, Simulation, Monotonic, Utc };
enum class Source { Unknown, Hardware, Gazebo, ManualFixture, GroundTruth };
enum class Calibration { Unknown, Raw, Calibrated, Estimated };
enum class Mode { Basic, Mapping, MappingWait, TerrainNav };
enum class MissionState {
    Boot, Standby, Descent, LandingCheck, Separation, Deployment, NavInit,
    Driving, Observation, NavUpdate, Finished, Recovering, SafeStop
};
enum class Stop { Normal, Safe, Emergency, Finished };
enum class Severity { Info, Warning, Error, Critical };
enum class Error {
    None, NotImplemented, SensorTimeout, GnssInvalid, AttitudeInvalid, EncoderFault,
    MotorStall, Overcurrent, DeploymentFailed, CaptureFailed, StereoPairInvalid,
    BufferFull, CanTimeout, WifiDisconnected, StaleCommand, ProtocolMismatch,
    UnexpectedReboot, InvalidConfiguration, ClockReset, InvalidCommand
};
using Vec3 = std::array<double, 3>;
struct Stamp {
    ClockDomain domain{ClockDomain::Unknown};
    std::int64_t ns{};
};
struct SampleMeta {
    Source source{Source::Unknown};
    Calibration calibration{Calibration::Unknown};
    Stamp stamp{};
    std::optional<std::int64_t> received_monotonic_ns;
    std::uint64_t sequence{};
    bool valid{};
    std::optional<double> accuracy;
};
struct Geographic {
    double latitude_deg{}, longitude_deg{}, altitude_m{}; // WGS84 ellipsoid
};
struct GnssData {
    SampleMeta meta;
    Geographic position;
    bool fix{};
    std::optional<double> horizontal_accuracy_m;
    std::optional<Vec3> velocity_enu_mps;
};
struct ImuData {
    SampleMeta meta;
    std::string frame;
    std::array<std::optional<double>, 3> accel_mps2, gyro_radps;
    bool gravity_removed{};
};
struct MagneticData { SampleMeta meta; std::string frame; Vec3 magnetic_t{}; };
struct BarometerData { SampleMeta meta; double pressure_pa{}; std::optional<double> temperature_c; };
struct EncoderSide { std::optional<std::int64_t> count; std::optional<double> shaft_radps; };
struct TrackOdometry {
    SampleMeta meta;
    double belt_mps{}, integrated_belt_m{};
    std::optional<double> equivalent_radps; // Uses the model odometry radius.
};
struct EncoderData {
    SampleMeta meta;
    EncoderSide left, right;
    std::optional<double> odometry_mps;
    std::array<std::optional<TrackOdometry>, 2> simulated_tracks;
};
struct PowerData { SampleMeta meta; std::optional<double> voltage_v, current_a, temperature_c; };
struct AttitudeData {
    SampleMeta meta;
    std::string frame, method;
    std::array<double, 4> quaternion_xyzw{0, 0, 0, 1};
    std::optional<double> yaw_rad;
};
struct NavigationData {
    SampleMeta meta;
    std::string frame, origin_id, method;
    Vec3 position_m{}, velocity_mps{};
};
struct SensorSnapshot {
    GnssData gnss;
    ImuData imu;
    MagneticData magnetic;
    BarometerData barometer;
    EncoderData encoder;
    PowerData power;
    AttitudeData attitude;
    NavigationData navigation;
};
inline constexpr std::uint16_t protocol_version = 1;
inline constexpr std::uint32_t drive_period_ms = 50, command_lifetime_ms = 300,
                               heartbeat_period_ms = 200, heartbeat_timeout_ms = 1000;
struct Session {
    std::uint64_t mission_id{}, sender_boot_id{}, receiver_boot_id{};
};
struct MessageHeader {
    std::uint16_t version{};
    Session session{};
    std::uint64_t sequence{};
    Stamp stamp;
};
struct DriveCommand {
    MessageHeader header{};
    std::uint64_t command_id{};
    double linear_mps{}, angular_radps{};
    std::uint32_t valid_for_ms{};
    bool enable{};
};
struct DriveStatus {
    std::uint64_t last_accepted_id{};
    std::array<double, 2> target_mps{};
    std::array<std::optional<double>, 2> measured_mps;
    Stop stop{Stop::Normal};
    Error fault{Error::None};
    bool moving{}, deployed{};
    bool valid{};
    std::optional<double> commanded_linear_mps, commanded_angular_radps;
    std::optional<std::int64_t> received_monotonic_ns;
    Stamp measured_at;
};
enum class EventState { Pending, Accepted, Running, Acquired, Held, Transferred, Complete, Failed };
struct DeployRequest {
    MessageHeader header{};
    std::uint64_t request_id{};
    std::uint32_t timeout_ms{};
    bool release_confirmed{}, landing_confirmed{};
};
struct DeployResult {
    std::uint64_t request_id{};
    EventState state{EventState::Pending};
    bool physically_confirmed{};
};
struct CaptureRequest {
    MessageHeader header{};
    std::uint64_t capture_id{};
    std::uint32_t timeout_ms{};
    std::string settings_id;
};
enum class ImageSide { Left, Right };
struct ImageMetadata {
    std::uint64_t capture_id{}, pair_id{};
    ImageSide side{ImageSide::Left};
    Stamp acquired_at;
    std::uint32_t width{}, height{};
    std::uint64_t size_bytes{};
    std::string format, calibration_id, digest;
};
class ImageResource {
public:
    virtual ~ImageResource() = default;
    virtual std::optional<std::vector<std::uint8_t>> readEncoded() const = 0;
};
struct ImageHandle { ImageMetadata metadata; std::shared_ptr<const ImageResource> resource; };
struct CaptureResult {
    std::uint64_t capture_id{};
    EventState state{EventState::Pending};
    Error error{Error::None};
};
struct CameraStatus {
    CaptureResult latest;
    std::optional<std::uint32_t> free_slots;
    bool ready{}, valid{};
    bool station_received{}; // Virtual receipt only when explicitly acknowledged.
};
struct GoalPosition {
    std::uint64_t id{};
    std::optional<Geographic> wgs84;
    std::optional<Vec3> local_m;
    std::string frame, origin_id;
};
struct PathCommand {
    MessageHeader header{};
    std::uint64_t id{};
    std::vector<GoalPosition> points;
    std::uint32_t valid_for_ms{};
    bool valid{};
};
struct ErrorEvent {
    Error code{Error::None};
    Severity severity{Severity::Info};
    Source source{Source::Unknown};
    Stamp at;
    std::uint64_t related_id{};
};
struct Telemetry {
    MessageHeader header{};
    MissionState state{MissionState::Boot};
    Mode mode{Mode::Basic};
    SensorSnapshot sensors;
    DriveStatus drive;
    CameraStatus camera;
};
struct DriveSettings {
    std::optional<double> track_width_m, radius_m, counts_per_turn, reduction;
    std::optional<double> simulated_odometry_radius_m;
    std::optional<int> left_sign, right_sign;
    std::optional<double> max_linear_mps, max_angular_radps, max_accel_mps2, max_pwm;
};
struct Clock {
    virtual ~Clock() = default;
    virtual Stamp monotonic() const = 0;
    virtual Stamp mission() const = 0;
    virtual Stamp utc() const = 0;
};
struct DriveTransport {
    virtual ~DriveTransport() = default;
    virtual bool publish(const DriveCommand&) = 0;
};
struct SensorProvider {
    virtual ~SensorProvider() = default;
    virtual SensorSnapshot snapshot() const = 0;
};
struct MotorPort {
    virtual ~MotorPort() = default;
    virtual void stop() = 0;
};
struct CameraPort {
    virtual ~CameraPort() = default;
    virtual bool request(const CaptureRequest&) = 0;
};
struct ImageStore {
    virtual ~ImageStore() = default;
    virtual std::optional<std::array<ImageHandle, 2>> find(std::uint64_t capture_id) const = 0;
    virtual bool acknowledgeSaved(std::uint64_t capture_id) = 0;
};
}
