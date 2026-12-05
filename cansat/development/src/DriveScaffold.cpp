#include "DriveScaffold.h"

DriveOutputs DriveScaffold::update(const DriveInputs& inputs, float dt) {
    // TODO: Drive担当: 指令の期限と状態を確認し、左右速度・制限・エンコーダー制御を担当する。
    // 未実装の間は安全な既定出力を返す。
    (void)inputs;
    (void)dt;
    return {};
}

ScaffoldResult DriveScaffold::configureMotorDriver() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::setPwm() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::driveForward() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::driveReverse() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::turn() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::stop() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::manageDeployment() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::trackState() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::handleCan() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::validateCommand() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::checkExpiry() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::safeStop() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::assessFault() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::recover() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}

ScaffoldResult DriveScaffold::measurePerformance() {
    // TODO: 担当処理を実装する。
    return ScaffoldResult::NotImplemented;
}
