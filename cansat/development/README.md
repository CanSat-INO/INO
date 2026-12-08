# 機体モジュールの開発用ひな形

担当者が編集する入口は `src/MainScaffold.cpp`、 `src/DriveScaffold.cpp`、 `src/CameraScaffold.cpp` の `update(const Inputs&, float dt)`。その担当のInput/Output型と `interfaces/include/ino/` の共通型を通じて仮想ベンチに接続する。

```bash
# リポジトリ直下。mainはdriveまたはcameraに置き換え可能
bash scripts/build-module.sh main
bash scripts/test-module.sh main
# 担当別の仮想ベンチとROS環境を起動した別端末から
bash scripts/run-module.sh main
```

`tests/{main,drive,camera}_smoke.cpp` は担当CPPを呼び、Mainの古い無効GNSS、Driveの欠損・期限切れ、Cameraの片側欠損で危険な要求や誤った完了が出ないことを検査する。自分の `update()` の試験は担当の `*_smoke.cpp` の `main()` に追加できる。 `tests/sdk.cpp` は未実装時の出力型の既定値・座標変換・安全ゲートを検査し、 `tests/resident.py` は担当実装から独立したExampleを試す。

担当別のAPI、入力の欠損の扱い、仮想ベンチの起動、他担当のMockおよび別PCの確認手順は [SDK開発ガイド](../../docs/setup/INO_SDK.md) を参照。

宣言・担当状態は `include/` に置く。[担当別開発ガイド](../../docs/development/README.md)と[教材・試験](../../docs/development/TESTING_GUIDE.md)を参照。

## PC と ESP32-S3 で共有する Drive の例

`include/DriveScaffold.h` と `src/DriveScaffold.cpp` が担当ロジックの入口です。`src/DriveKinematics.cpp` は車体の並進・ヨー速度とトレッド幅から左右履帯速度を計算します。左・右の順で m/s を返し、無効な入力やオーバーフローは空値になります。車体・モーターの上限、指令期限、展開許可は担当ロジックとアダプターで処理します。

- PCではリポジトリ直下で `cmake -S cansat/development -B /tmp/ino-build`、`cmake --build /tmp/ino-build`、`ctest --test-dir /tmp/ino-build --output-on-failure` を実行します。計算と既存SDKを検証します。
- ESP32-S3の確認はリポジトリ直下で `pio run -d cansat/main`、`pio run -d cansat/drive`、`pio run -d cansat/camera`。PlatformIOの `platformio_sdk.py` が各プロジェクトに担当の元CPPをリンクします。担当が共有CPPを増やすときはCMakeとこのソース一覧、および利用する数値試験のリンク対象を確認します。
- 各ファームウェアの `setup()` は固定入力で担当CPPを1回呼び、シリアル115200に `Main SDK fixture`、`Drive SDK fixture`、`Camera SDK fixture` と診断値を出す構成です。初期値の `diagnostic=1` は `NotImplemented`。Driveの計算チェックは別行です。センサー、CAN、Wi-Fi、モーター・展開の接続は担当の実機アダプターで追加します。

共有境界はC++17です。Driveの計算経路は固定長の `std::array` と `std::optional` を値で返し、動的確保を行いません。共有SDK全体には `std::string`、`std::vector` や画像の共有ポインターもあるため、Main・Cameraのヒープ上限、画像の寿命、スタック、最悪処理時間は各アダプターの接続時に計測します。現在のインターフェースはDrive周期50 ms・指令期限300 msを定義しています。自己確認に渡す0.05秒は試験入力です。ファームウェア側の実周期はドライバー接続後に単調時計で計測します。
