# 落下開始を判定する

[担当の目次](MAIN_GUIDE.md) · [共通の編集・提出手順](../setup/TEAM_WORKFLOW.md)

**環境** 軽量構成で実行できます。先に[仮想入力](MAIN_1.md)のログを用意します。

1. [MainScaffold.h](../../cansat/development/include/MainScaffold.h) の `MainSensorReadings readings_;` の直後が、周期をまたぐ観測履歴の置き場所です。必要な入力と単位、何回の連続観測を条件とするか、欠損時に履歴をどう扱うかを実装前に記録します。
2. [MainScaffold.cpp](../../cansat/development/src/MainScaffold.cpp) の `sampleSensors(inputs.sensors);` の後に処理を追加します。気圧を読む例は `if (const auto pressure = readings_.pressure_pa) { /* *pressure は Pa */ }` です。既存の末尾 `return {};` を出力変数 `MainOutputs output{};` と `return output;` に置き換え、判定成立時だけ `output.state = ino::MissionState::Descent;` を設定します。判定にはCSVから選んだ観測値を使います。
3. [main_smoke.cpp](../../cansat/development/tests/main_smoke.cpp) の最後の `return 0;` の直前に試験を足します。新しい `MainScaffold` を通常降下用と放出なし用に各1個作り、同じ個体に各シナリオの入力を順に渡します。各入力では `inputs.now` を進め、入力の有効性を設定して `update(inputs, 0.05f)` を呼びます。正例は履歴がそろった周期に `Descent`、負例は全周期で `Descent` 以外を期待します。
4. GUIのMain PC試験を通し、高速数値試験で `crane`、`no-release`、`sensor-faults` を比較します。 `events.csv` で遷移を見て、`result.json` で初検知時刻と禁止要求を確認します。

**完了条件** 通常降下で検知でき、放出なしで誤検知せず、禁止要求0件。閾値と欠損時の動作をPRに記載します。

**次へ** [着地と再起動の試験](MAIN_LANDING.md)。
