#include "DriveKinematics.h"

#include <limits>

int main() {
    using ino::drive::trackSpeeds;
    const auto forward = trackSpeeds(0.25, 0.0, 0.5);
    const auto turn = trackSpeeds(0.25, 0.5, 0.5);
    const auto reverse = trackSpeeds(-0.25, -0.5, 0.5);
    const double huge = std::numeric_limits<double>::max();
    return forward && (*forward)[0] == 0.25 && (*forward)[1] == 0.25
        && turn && (*turn)[0] == 0.125 && (*turn)[1] == 0.375
        && reverse && (*reverse)[0] == -0.125 && (*reverse)[1] == -0.375
        && !trackSpeeds(0.0, 0.0, 0.0)
        && !trackSpeeds(0.0, std::numeric_limits<double>::quiet_NaN(), 0.5)
        && !trackSpeeds(huge, huge, huge) ? 0 : 1;
}
