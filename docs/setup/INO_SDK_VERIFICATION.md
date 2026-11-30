# INØ SDK v1.0 配布判定

**P0は担当アルゴリズム開発用として条件付き先行配布。** Ubuntu 26.04、ROS 2 Lyrical、Gazebo Jetty、loopback Zenohを使う。別PCでは [担当別の確認手順](INO_SDK.md#別pcでの確認手順) を実施する。仮想走行許可は同一Linuxホスト内の開発用。ESP32上のSDK組み込みと物理出力は未検証。

2026-11-30に取得した最新 `origin/main` は `e03846d940d9cafdfd918720872f1b1961ea3945`。PR #62の分岐点および添付仕様書の基準と一致。実装ブランチは `codex/ino-sdk-v1`。

## 配布される契約と確認範囲

| 仕様STEP | 確認済みの範囲 |
|---|---|
| 01・10 共通基盤・配布 | ROS非依存C++17、既存Scaffoldの `update()`、担当別build/test/run、CI。共通出力の未実装時既定値と担当コードの試験を分離。既存の短命Exampleも利用可能。 |
| 02・03 Drive | v/ω・期限・状態・論理展開。履帯中心間距離0.227 m、仮想速度上限0.2 m/s・0.5 rad/s、左右別の履帯速度と積算値。仮想等価半径0.030 mはモデル履帯高の半分。実機の駆動輪半径、PPR、軸回転・カウントは空。 |
| 04 センサー | Gazebo NavSat・IMU・姿勢・車体オドメトリ。固定GNSS fixtureと評価用Ground Truthを区別。時刻、鮮度、座標変換を提供。 |
| 05 Main | WGS84ゴールの指定、Drive指令観測、Cameraの状態、撮影・論理展開・通常停止と異常停止の連携。未取得の実測値・診断は空。航法とFSMの担当実装はTODO。 |
| 06 Camera/Vision/GS | 既存の同期ステレオ、PNG/CDR、ID・取得時刻・画像読取・保持、Mock地上局の受信通知。点群、実カメラ校正、FIFO、本番保存ACKは未実装。 |
| 07・08 通信・試験 | 既存仮想JSON、常駐Adapter、Mock、Module Test Lab、既存SILを利用。v18由来の欠損・遅延・重複はライブベンチにも注入可能。実機CAN/TWELITE/Wi-Fi仕様は共同設計項目。 |
| 09 安全 | 単調時計、送受信boot、連番、有限値・範囲、センサー鮮度、確認済みの仮想release/landing/deploymentで走行を制限。 |

左右の履帯データはJettyのベルト速度と積算値。駆動軸や対地速度の計測値は別途必要。[TrackControllerソース](https://raw.githubusercontent.com/gazebosim/gz-sim/gz-sim10/src/systems/track_controller/TrackController.cc) · [TrackedVehicleソース](https://raw.githubusercontent.com/gazebosim/gz-sim/gz-sim10/src/systems/tracked_vehicle/TrackedVehicle.cc)

## 停止と復帰

Benchは仮想Drive要求を発行から250 ms以内に一度だけ受理し、Mainの指令期限も超えない。SDK指令上限300 msと独立速度ゲート350 msを維持。Heartbeatで延長しない。停止時は保留要求を捨てる。ROS発行元の重複検出には発見時間が含まれる。

GNSS・IMU・姿勢の鮮度を失うと `input_lost` で仮想出力を停止する。一時的な入力途絶からの復帰には、必要入力の鮮度、論理走行許可、現在のセッションで発行される新規指令が必要。 `Safe`、 `Emergency`、 `Finished` は停止をラッチし、センサー配信だけの復帰では解除しない。別途、時計停止・逆行ではAdapterの保留入力を捨てる。

## 試験証跡

| 試験 | 証跡と判定 |
|---|---|
| T01・T02–T05 | CTest 5件。担当別コンパイル、共通の未実装出力既定値、座標・時刻と安全ゲート、接続Example。隔離コピーで3担当の `update()` を呼び出すと失敗する実装に差し替え、担当別スクリプトが通ることを確認。pytestは398件成功・18件skip（配布ZIP・インストーラー用）。PlatformIO、ROS、WebはPRのChecksを参照。 |
| T06・T14 | Lyrical/Jetty 10.5.0/Zenoh、同一WSL2機。Main・Drive両ExternalのExampleでゴール指定・論理展開・NavSat位置変化・左右履帯入力・通常停止後のゼロを確認（`c8f632e`、domain 179）。担当アルゴリズムの結合は未実施。 |
| T07–T09 | 古い指令、別boot、重複・逆順、指令途絶、遅延応答をホストと該当ライブ試験で確認。 `delay_drive_ack` の22出力は全てゼロ（domain 178）。Drive再起動、二重発行元（domain 180）、Gazebo pause/resume・時刻リセット（domain 181）では新規指令までゼロ。障害の全組合せは未検証。 |
| T10 | 未設定の制限、無許可、緊急停止ラッチをホストで確認。実機I/O未接続。 |
| T13 | **ライブPASS。** GNSS・IMUを個別に遮断し、両方で `input_lost`、ゼロ維持、配信復帰後の新規指令による再開を確認。下記の試験条件を参照。 |
| T15 | Camera External / Main Mock / Station Mockで同期ペアID 1、画像読取・保持・Mock受信を確認（`28498b5`、domain 175）。 |
| T11–T12・T16–T19 | 担当コードのBASICと左右制御、点群、校正照合、転送異常の網羅、Stop and Go／SLAMは後続。 |
| T20–T21 | 別PC、物理通信Codec、電装・NVS・実機停止距離は未検証。 |

### GNSS・IMU途絶試験

`94ca7ca`、domain 182、Main/Drive両External。固定GNSSは使わず、論理展開だけをfixtureで確認。GazeboのGNSS・IMUをそれぞれ `/probe/raw_gnss`、 `/probe/raw_imu` にリマップし、ROSリレーから元のトピックへの配信を走行中に一方ずつ約1.45秒遮断した。Gazeboが配信を継続していることを元トピック側で確認した。試験用Mainは隔離した一時ヘッダーからビルドし、同じTemplate接続とゲートに毎周期0.06 m/sを要求し続けた。担当ソースは変更していない。

| 遮断 | 遮断から最初のゼロ出力 | 配信再開から非ゼロ出力 | 結果 |
|---|---:|---:|---|
| GNSSのみ | 650 ms | 535 ms | `input_lost`、遮断中は失効後ゼロを維持。 |
| IMUのみ | 796 ms | 308 ms | `input_lost`、遮断中は失効後ゼロを維持。 |

時刻は試験ノードの単調時計で観測した単回値。 `/virtual/internal_drive` の指令であり、機体の停止距離・保証された最大時間は未測定。証跡は実行機の `/tmp/ino-sdk-sensor-loss.fGavm2`。ZenohのHLC時刻差警告と負荷による接続Exampleのばらつきは以前の試験で観測。各端末の同一domain/RMWを確認し、再現時にはログを残す。

## 残作業

- **12/19まで** — MainのBASIC航法・ゴール判定・停止／復帰、Driveの差動運動学・飽和・加減速、CameraのID別保持・再送方針、Visionの同期ペアからの点群を担当者が実装。別PCで担当別ベンチを確認し、両Externalで担当コードを結合。12/18までに異常試験・ログ・デモ動画を準備。
- **実機統合時** — モーター・MCU・PPR/CPR・減速比・駆動輪半径・ピン、CAN/TWELITE/Wi-Fi、FIFO・校正・保存ACKを確定。実機のセッション・ウォッチドッグ、NVS再起動照合、電装保護、物理展開、屋外試験と停止距離を検証。
