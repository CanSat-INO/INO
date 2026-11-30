#pragma once
#include "ino/math.hpp"

namespace ino {
struct DrivePermit {
    bool release_confirmed{}, landing_confirmed{}, deployment_confirmed{};
    bool fault{}, emergency{};
    Mode mode{Mode::Basic};
    bool ready() const {
        return release_confirmed && landing_confirmed && deployment_confirmed &&
               !fault && !emergency && mode == Mode::Basic;
    }
};
struct VelocityLimits {
    double linear_mps{}, angular_radps{};
    bool valid() const {
        return std::isfinite(linear_mps) && linear_mps > 0 &&
               std::isfinite(angular_radps) && angular_radps > 0;
    }
    bool allows(double linear, double angular) const {
        return valid() && std::isfinite(linear) && std::isfinite(angular) &&
               std::abs(linear) <= linear_mps && std::abs(angular) <= angular_radps;
    }
};

// clock_verified is supplied by the transport. The bench shares the host
// monotonic clock. A physical transport must establish its own freshness proof.
class DriveGate {
public:
    void begin(Session session, Stamp now, bool clock_verified) {
        if (session_.mission_id == session.mission_id &&
            session_.sender_boot_id == session.sender_boot_id &&
            session_.receiver_boot_id == session.receiver_boot_id) {
            invalidate();
            return;
        }
        if (session_.mission_id != session.mission_id && stop_ == Stop::Finished)
            stop_ = Stop::Normal;
        session_ = session;
        verified_ = clock_verified && now.domain == ClockDomain::Monotonic &&
                    now.ns >= 0 && session.mission_id && session.sender_boot_id && session.receiver_boot_id;
        established_ns_ = now.ns;
        last_now_ns_ = now.ns;
        last_sequence_ = 0;
        last_command_id_ = 0;
        invalidate();
    }

    bool accept(const DriveCommand& cmd, Stamp now, const DrivePermit& permit,
                const VelocityLimits& limits) {
        const auto& h = cmd.header;
        if (!observe(now, permit) || h.version != protocol_version ||
            h.session.mission_id != session_.mission_id ||
            h.session.sender_boot_id != session_.sender_boot_id ||
            h.session.receiver_boot_id != session_.receiver_boot_id ||
            h.sequence <= last_sequence_ || cmd.command_id <= last_command_id_ ||
            h.stamp.ns < established_ns_ || !fresh(cmd, now) ||
            !limits.allows(cmd.linear_mps, cmd.angular_radps)) {
            invalidate();
            return false;
        }
        last_sequence_ = h.sequence;
        last_command_id_ = cmd.command_id;
        command_ = cmd.enable ? std::make_optional(cmd) : std::nullopt;
        return cmd.enable;
    }

    std::optional<DriveCommand> output(Stamp now, const DrivePermit& permit) {
        if (!observe(now, permit) || (command_ && !fresh(*command_, now))) invalidate();
        return command_;
    }

    void invalidate() { command_.reset(); }
    void finish() { stop_ = Stop::Finished; invalidate(); }
    void trip(Stop reason) {
        if (stop_ != Stop::Finished && (stop_ != Stop::Emergency || reason == Stop::Emergency))
            stop_ = reason;
        invalidate();
    }
    bool rearm(const DrivePermit& permit, bool explicit_emergency_clear) {
        if (!permit.ready() || stop_ == Stop::Finished ||
            (stop_ == Stop::Emergency && !explicit_emergency_clear)) return false;
        stop_ = Stop::Normal;
        invalidate();
        established_ns_ = last_now_ns_;
        return true;
    }

private:
    static bool fresh(const DriveCommand& cmd, Stamp now) {
        return cmd.valid_for_ms <= command_lifetime_ms &&
               isFresh(cmd.header.stamp, now, std::int64_t{cmd.valid_for_ms} * 1000000);
    }
    bool observe(Stamp now, const DrivePermit& permit) {
        if (now.domain != ClockDomain::Monotonic || now.ns < last_now_ns_) {
            verified_ = false;
            trip(Stop::Safe);
            return false;
        }
        last_now_ns_ = now.ns;
        if (permit.emergency) trip(Stop::Emergency);
        else if (!permit.ready()) trip(Stop::Safe);
        return verified_ && stop_ == Stop::Normal;
    }
    Session session_{};
    std::int64_t established_ns_{}, last_now_ns_{};
    std::uint64_t last_sequence_{}, last_command_id_{};
    bool verified_{};
    Stop stop_{Stop::Normal};
    std::optional<DriveCommand> command_;
};
}
