#include "CameraScaffold.h"

CameraOutputs CameraScaffold::update(const CameraInputs& inputs, float dt) {
    // TODO: Camera担当: 撮影IDと左右画像を照合し、保持・受信確認・解放を担当する。
    // 未実装の間は安全な既定出力を返す。
    (void)inputs;
    (void)dt;
    return {};
}

ScaffoldResult CameraScaffold::configureCamera() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult CameraScaffold::captureFrame() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult CameraScaffold::associateStereoPair() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult CameraScaffold::trackCaptureMetadata() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult CameraScaffold::handleCan() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult CameraScaffold::connectWifi() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult CameraScaffold::transferImage() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult CameraScaffold::manageBuffer() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult CameraScaffold::recover() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult CameraScaffold::measurePerformance() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}
