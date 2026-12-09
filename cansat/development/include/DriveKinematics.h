#pragma once

#include <array>
#include <optional>

namespace ino::drive {

// Left and right track speeds in m/s. Positive yaw turns toward the left.
std::optional<std::array<double, 2>> trackSpeeds(
    double linear_mps, double yaw_radps, double track_width_m);

} // namespace ino::drive
