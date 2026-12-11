# 仮想センサーの観察と入力検査

[担当の目次](MAIN_GUIDE.md) · [共通の編集・提出手順](../setup/TEAM_WORKFLOW.md)

**環境** 軽量構成で実行できます。保存済みの `sensors.csv` と `timeseries.png` でも観察できます。

1. ホームの「Main：高速数値試験」でControllerを「SDK（担当者用）」にし、Seed 27で `crane` と `no-release` を1回ずつ実行します。「PNG・CSV・結果・ログ」で `sensors.csv` を選び、`sdk_imu_*`、`sdk_barometer_*`、`*_sample_state` を同じ時刻で読みます。[画面写真](../setup/images/main-run.png)
2. [MainScaffold.cpp](../../cansat/development/src/MainScaffold.cpp) の `sampleSensors(inputs.sensors)` を検索します。ひな型は周期ごとに `readings_` を作り直します。`meta.valid` が真でも数値が不適切な場合を確認するため、[main_smoke.cpp](../../cansat/development/tests/main_smoke.cpp) の `main()` 末尾の `return 0;` の直前に追加します。

```cpp
    snapshot.barometer.meta.valid = true;
    snapshot.barometer.pressure_pa = 0;
    controller.update(inputs, 0.05f);
    if (controller.sensorReadings().pressure_pa) {
        std::cerr << "Zero pressure was accepted\n";
        return 1;
    }
```

3. 保存し、Test Labホームの「担当コードをビルド・試験」→「Main」→「ビルドしてPC試験を実行」を押します。失敗した場合はログの担当テスト名と最初のエラーを確認します。。通常降下と放出なしで、落下判定に使えそうな観測値と欠損時に使える入力を記録します。

**完了条件** 既存の正常入力検査と今回の無効気圧検査が共に通り、CSVで有効な値と欠損を見分けられます。

**次へ** [落下と着地の判定](MAIN_2.md)。
