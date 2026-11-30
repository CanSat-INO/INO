#pragma once
#include "ScaffoldResult.h"
#include "ino/types.hpp"

struct CameraInputs {
    std::optional<ino::CaptureRequest> request;
    std::optional<std::array<ino::ImageHandle, 2>> pair; ino::Stamp now;
    ino::CameraStatus status;
};
struct CameraOutputs {
    ino::CaptureResult result;
    ino::Error diagnostic{ino::Error::NotImplemented};
};

class CameraScaffold {
public:
    CameraOutputs update(const CameraInputs&, float) {
        // TODO: Implement capture state, retention and verified transfer acknowledgements.
        return {};
    }

    ScaffoldResult configureCamera() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult captureFrame() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult associateStereoPair() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult trackCaptureMetadata() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult handleCan() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult connectWifi() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult transferImage() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult manageBuffer() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult recover() { return ScaffoldResult::NotImplemented; }
    ScaffoldResult measurePerformance() { return ScaffoldResult::NotImplemented; }
};
