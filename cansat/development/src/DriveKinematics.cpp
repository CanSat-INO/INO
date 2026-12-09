#include "DriveKinematics.h"

#include <cmath>

namespace ino::drive {

std::optional<std::array<double, 2>> trackSpeeds(
    double linear_mps, double yaw_radps, double track_width_m) {
    if (!std::isfinite(linear_mps) || !std::isfinite(yaw_radps)
        || !std::isfinite(track_width_m) || track_width_m <= 0.0) {
        return std::nullopt;
    }
    const double turn_mps = (track_width_m * 0.5) * yaw_radps;
    const double left = linear_mps - turn_mps;
    const double right = linear_mps + turn_mps;
    if (!std::isfinite(left) || !std::isfinite(right)) {
        return std::nullopt;
    }
    return std::array<double, 2>{left, right};
}

} // namespace ino::drive
