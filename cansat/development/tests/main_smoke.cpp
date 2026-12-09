#include "MainScaffold.h"

#include <iostream>
#include <type_traits>
#include <utility>

static_assert(std::is_same_v<
    decltype(std::declval<MainScaffold&>().update(std::declval<const MainInputs&>(), 0.05f)),
    MainOutputs>);

int main() {
    MainScaffold controller;
    MainInputs inputs{};
    inputs.now = {ino::ClockDomain::Simulation, 2000000000};
    // A last known position remains in memory after the GNSS fix is lost.
    inputs.sensors.gnss.meta.stamp = {ino::ClockDomain::Simulation, 100000000};
    inputs.sensors.gnss.position = {30.0, 131.0, 20.0};
    const auto output = controller.update(inputs, 0.05f);
    if (output.drive.enable || output.deploy) {
        std::cerr << "Stale invalid GNSS, no landing or deployment: drive/deploy requested\n";
        return 1;
    }
    return 0;
}
