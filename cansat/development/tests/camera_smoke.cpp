#include "CameraScaffold.h"

#include <iostream>
#include <type_traits>
#include <utility>

static_assert(std::is_same_v<
    decltype(std::declval<CameraScaffold&>().update(std::declval<const CameraInputs&>(), 0.05f)),
    CameraOutputs>);

int main() {
    CameraScaffold controller;
    CameraInputs inputs{};
    inputs.now = {ino::ClockDomain::Monotonic, 1000000000};
    ino::CaptureRequest request{};
    request.header = {ino::protocol_version, {1, 2, 3}, 1, inputs.now};
    request.capture_id = 7;
    request.timeout_ms = 300;
    inputs.request = request;
    inputs.status.ready = inputs.status.valid = true;

    const auto incomplete = [](ino::EventState state) {
        return state == ino::EventState::Pending || state == ino::EventState::Accepted
            || state == ino::EventState::Running || state == ino::EventState::Failed;
    };
    if (!incomplete(controller.update(inputs, 0.05f).result.state)) {
        std::cerr << "Request without images reported acquisition or delivery\n";
        return 1;
    }
    inputs.pair.emplace();
    auto& left = (*inputs.pair)[0].metadata;
    left.capture_id = left.pair_id = request.capture_id;
    left.side = ino::ImageSide::Left;
    // Right slot has no matching image.
    if (!incomplete(controller.update(inputs, 0.05f).result.state)) {
        std::cerr << "Left image alone reported stereo acquisition or delivery\n";
        return 1;
    }
    return 0;
}
