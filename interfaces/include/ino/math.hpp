#pragma once
#include "ino/types.hpp"
#include <cmath>

namespace ino {
inline constexpr double pi = 3.14159265358979323846;
inline double degToRad(double angle) { return angle * (pi / 180.0); }
inline double radToDeg(double angle) { return angle * (180.0 / pi); }
inline double wrapAngleRad(double angle) {
    double wrapped = std::remainder(angle, 2 * pi);
    return wrapped >= pi ? wrapped - 2 * pi : wrapped;
}
inline double headingToEnuYaw(double true_heading_rad) {
    return wrapAngleRad(pi / 2 - true_heading_rad);
}
inline bool isFresh(Stamp sample, Stamp now, std::int64_t lifetime_ns) {
    return sample.domain != ClockDomain::Unknown && sample.domain == now.domain &&
           sample.ns >= 0 && now.ns >= sample.ns && lifetime_ns > 0 &&
           now.ns - sample.ns < lifetime_ns;
}
inline bool validGeographic(const Geographic& geo) {
    return std::isfinite(geo.latitude_deg) && std::abs(geo.latitude_deg) <= 90 &&
           std::isfinite(geo.longitude_deg) && std::abs(geo.longitude_deg) <= 180 &&
           std::isfinite(geo.altitude_m);
}
inline std::optional<Vec3> toLocalEnu(const Geographic& point, const Geographic& origin) {
    if (!validGeographic(point) || !validGeographic(origin)) return std::nullopt;
    const auto ecef = [](const Geographic& geo) -> Vec3 {
        constexpr double a = 6378137.0, e2 = 6.69437999014e-3;
        const double lat = degToRad(geo.latitude_deg), lon = degToRad(geo.longitude_deg);
        const double n = a / std::sqrt(1 - e2 * std::sin(lat) * std::sin(lat));
        return {(n + geo.altitude_m) * std::cos(lat) * std::cos(lon),
                (n + geo.altitude_m) * std::cos(lat) * std::sin(lon),
                (n * (1 - e2) + geo.altitude_m) * std::sin(lat)};
    };
    const auto a = ecef(point), b = ecef(origin);
    const double x = a[0] - b[0], y = a[1] - b[1], z = a[2] - b[2];
    const double lat = degToRad(origin.latitude_deg), lon = degToRad(origin.longitude_deg);
    const double east = -std::sin(lon) * x + std::cos(lon) * y;
    const double h = std::cos(lon) * x + std::sin(lon) * y;
    Vec3 result{east, -std::sin(lat) * h + std::cos(lat) * z,
                std::cos(lat) * h + std::sin(lat) * z};
    for (double coordinate : result) if (!std::isfinite(coordinate)) return std::nullopt;
    return result;
}
}
