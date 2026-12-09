#include <Arduino.h>
#include "DriveKinematics.h"
#include "DriveScaffold.h"

void setup() {
    // Compile/link proof on a development board. This does not arm hardware.
    Serial.begin(115200);
    DriveScaffold controller;
    const auto idle = controller.update(DriveInputs{}, 0.05f);
    Serial.printf("Drive SDK fixture: diagnostic=%d\n", static_cast<int>(idle.diagnostic));
    const auto tracks = ino::drive::trackSpeeds(0.25, 0.5, 0.5);
    const bool idle_safe = !idle.motor_pwm
        || ((*idle.motor_pwm)[0] == 0.0 && (*idle.motor_pwm)[1] == 0.0);
    const bool ok = tracks && (*tracks)[0] == 0.125 && (*tracks)[1] == 0.375
        && idle_safe;
    Serial.println(ok ? "Drive SDK smoke: PASS" : "Drive SDK smoke: FAIL");
}

void loop() {
    delay(100);
}
