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
