#include "CameraScaffold.h"
#include <Arduino.h>
#include "CameraModule.h"

void setup() {
    Serial.begin(115200);
    CameraScaffold controller;
    const auto output = controller.update(CameraInputs{}, 0.05f);
    Serial.printf("Camera SDK fixture: diagnostic=%d capture_state=%d\n",
                  static_cast<int>(output.diagnostic), static_cast<int>(output.result.state));
}

void loop() {
    delay(100);
}
