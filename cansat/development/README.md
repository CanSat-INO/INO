# 機体モジュールの開発用ひな形

担当者が編集する入口は `src/MainScaffold.cpp`、 `src/DriveScaffold.cpp`、 `src/CameraScaffold.cpp` の `update(const Inputs&, float dt)`。その担当のInput/Output型と `interfaces/include/ino/` の共通型を通じて仮想ベンチに接続する。

```bash
# リポジトリ直下。mainはdriveまたはcameraに置き換え可能
bash scripts/build-module.sh main
bash scripts/test-module.sh main
# 担当別の仮想ベンチとROS環境を起動した別端末から
bash scripts/run-module.sh main
```

`tests/{main,drive,camera}_smoke.cpp` は各担当の入出力シグネチャと分離した実装の呼出しを検査する。自分の `update()` の試験は担当の `*_smoke.cpp` の `main()` に追加できる。 `tests/sdk.cpp` は未実装時の出力型の既定値・座標変換・安全ゲートを検査し、 `tests/resident.py` は担当実装から独立したExampleを試す。

担当別のAPI、入力の欠損の扱い、仮想ベンチの起動、他担当のMockおよび別PCの確認手順は [SDK開発ガイド](../../docs/setup/INO_SDK.md) を参照。

宣言・担当状態は `include/` に置く。[担当別開発ガイド](../../docs/development/README.md)と[教材・試験](../../docs/development/TESTING_GUIDE.md)を参照。

## PC と ESP32-S3 で共有する Drive の例

`include/DriveScaffold.h` と `src/DriveScaffold.cpp` が担当ロジックの入口です。`src/DriveKinematics.cpp` は車体の並進・ヨー速度とトレッド幅から左右履帯速度を計算します。左・右の順で m/s を返し、無効な入力やオーバーフローは空値になります。車体・モーターの上限、指令期限、展開許可は担当ロジックとアダプターで処理します。

- PCではリポジトリ直下で `cmake -S cansat/development -B /tmp/ino-build`、`cmake --build /tmp/ino-build`、`ctest --test-dir /tmp/ino-build --output-on-failure` を実行します。計算と既存SDKを検証します。
- ESP32-S3のコンパイル確認は `pio run -d cansat/drive -e esp32s3_example` です。`platformio_drive.py` が元の `DriveScaffold.cpp` と `DriveKinematics.cpp` をビルドに追加します。`cansat/drive/src/main.cpp` はArduino側の入口で、書き込み後の自己確認はシリアル115200の `Drive SDK smoke` に出力する構成です。今回はビルドとリンクを確認しました。モーター出力配線と実ボード上の実行は未確認です。
- Main・Cameraを接続する際は対応するScaffoldと必要な共有CPPを各ファームウェアのビルドへ追加し、`update(inputs, dt)` の前後でセンサー、CANやWi-Fi、GPIO、画像バッファの変換を行います。ROSやArduinoの型は共有ロジックの引数に入れません。

共有境界はC++17です。Driveの計算経路は固定長の `std::array` と `std::optional` を値で返し、動的確保を行いません。共有SDK全体には `std::string`、`std::vector` や画像の共有ポインターもあるため、Main・Cameraのヒープ上限、画像の寿命、スタック、最悪処理時間は各アダプターの接続時に計測します。現在のインターフェースはDrive周期50 ms・指令期限300 msを定義しています。自己確認に渡す0.05秒は試験入力です。ファームウェア側の実周期はドライバー接続後に単調時計で計測します。
