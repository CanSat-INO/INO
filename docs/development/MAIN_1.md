# Main 1　仮想入力と落下判定

[担当の目次](MAIN_GUIDE.md) · [開発スタートガイド](../setup/TEAM_START.md)

## ゴールと準備

`crane` と `no-release` をSeed 27で実行。`sensors.csv` の `sdk_imu_*` と `sdk_barometer_*` を同じ時刻で読み、気圧欠損なら `readings_.pressure_pa` が空になることを確認します。

## 編集と試験

1. VS Codeで配布版を開きます。共有C++の実装は `cansat/development/src/`、ヘッダーは `include/`、PC試験は `tests/` にあります。今回開く場所は MainScaffold.cpp の `MainScaffold::update` と `main_smoke.cpp` です。
2. 同じcontrollerに待機から降下へ進む入力を順に渡し、判断の履歴を `MainScaffold.h` に持たせます。`Descent` に入る条件を実装し、落下なしでは入らない期待値を追加します。
3. 保存してTest Labの「担当コードをビルド・試験」で自分の担当を選び、「ビルドしてPC試験を実行」を押します。実機・結合段階は対象のログも別に残します。

## 完了条件と次の作業

通常降下の初回検知時刻と放出なしの判定件数を `events.csv` と `result.json` で確認。入力が取れないときはまずCSVの `*_sample_state` を見ます。

**次へ** [着地・入力異常・再起動](MAIN_2.md)。

[試験とログの詳細](TESTING_GUIDE.md) · [異常時の切り分け](../setup/TROUBLESHOOTING.md)
