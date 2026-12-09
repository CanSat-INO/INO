#pragma once
#include "ScaffoldResult.h"
#include "ino/types.hpp"

struct CameraInputs {
    std::optional<ino::CaptureRequest> request;
    std::optional<std::array<ino::ImageHandle, 2>> pair; ino::Stamp now;
    ino::CameraStatus status;

    // Read just the requested side; capture IDs and retention belong to the controller.
    std::optional<std::vector<std::uint8_t>> readFrame(ino::ImageSide side) const {
        if (!pair) return std::nullopt;
        const auto& image = (*pair)[side == ino::ImageSide::Left ? 0 : 1];
        if (image.metadata.side != side || !image.resource) return std::nullopt;
        auto bytes = image.resource->readEncoded();
        if (!bytes || bytes->empty() || bytes->size() != image.metadata.size_bytes) return std::nullopt;
        return bytes;
    }
};
struct CameraOutputs {
    ino::CaptureResult result;
    ino::Error diagnostic{ino::Error::NotImplemented};
};

class CameraScaffold {
public:
    CameraOutputs update(const CameraInputs& inputs, float dt);

    ScaffoldResult configureCamera();
    ScaffoldResult captureFrame();
    ScaffoldResult associateStereoPair();
    ScaffoldResult trackCaptureMetadata();
    ScaffoldResult handleCan();
    ScaffoldResult connectWifi();
    ScaffoldResult transferImage();
    ScaffoldResult manageBuffer();
    ScaffoldResult recover();
    ScaffoldResult measurePerformance();
};
