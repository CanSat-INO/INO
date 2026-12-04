#include <Arduino.h>
#include <Wire.h>

#include "BoardConfig.h"
#include "CanSatData.h"
#include "drivers/MMC5603.h"
#include "tasks/MagTask.h"
#include "tasks/SensorBus.h"

// MMC5603NJから100msごとに磁気データを取得する
void MagTask(void *pvParameters)
{
    (void)pvParameters;

    // センサードライバのインスタンスを生成
    MMC5603 mag(Wire);

    bool initialized = false;
    bool firstAttempt = true;

    TickType_t lastRetry = 0;
    TickType_t lastWake = xTaskGetTickCount();

    const TickType_t period = pdMS_TO_TICKS(100);
    const TickType_t retryPeriod = pdMS_TO_TICKS(5000);

    for (;;)
    {
        TickType_t now = xTaskGetTickCount();

        // 初回、または初期化失敗から5秒経過したら再試行
        if (!initialized &&
            (firstAttempt || now - lastRetry >= retryPeriod))
        {
            firstAttempt = false;
            lastRetry = now;

            if (take_sensor_bus(pdMS_TO_TICKS(50)))
            {
                initialized = mag.begin();
                give_sensor_bus();
            }

            Serial.printf(
                "[MagTask] init %s\n",
                initialized ? "OK" : "FAILED"
            );
        }

        MMC5603::MagData data{};
        bool valid = false;

        // I2Cバスを確保して測定値を取得
        if (initialized &&
            take_sensor_bus(pdMS_TO_TICKS(20)))
        {
            valid = mag.read(data);
            give_sensor_bus();
        }

        // 共有データへ保存
        // 方位角は今回の担当外なので0にしておく
        if (valid)
        {
            update_mag_data(
                data.magX,
                data.magY,
                data.magZ,
                0.0f,
                true
            );
        }
        else
        {
            update_mag_data(
                0.0f, 0.0f, 0.0f,
                0.0f, false
            );
        }

        // 100ms周期で繰り返す
        vTaskDelayUntil(&lastWake, period);
    }
}