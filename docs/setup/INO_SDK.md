# INØ SDK v1.0 開発ガイド

12月19日のOBG会に向け、最初に Main と Drive の担当別ベンチを動かす。正式環境は Ubuntu 26.04 / ROS 2 Lyrical / Gazebo Jetty / loopback Zenoh。WSL2ではLinuxホーム配下で作業する。

## 12月4日までの疎通確認

初回はリポジトリ直下で `bash scripts/setup.sh` と `bash scripts/doctor.sh` を実行する。変更は担当者の機能ブランチに置く。

```bash
bash scripts/test-module.sh main
bash scripts/test-module.sh drive
```

第1端末で Main のベンチを起動する。付属の Main Example は1回だけ仮想ステレオ撮影を要求する。

```bash
export ROS_DOMAIN_ID=67
bash ros2_ws/src/ino_mission_sim/scripts/start-virtual.sh bench:=main
```

第2端末で同じドメインを設定する。

```bash
export ROS_DOMAIN_ID=67
source scripts/sim-environment.sh
ino_sim_wait
bash scripts/run-module.sh main example
```

開始時の出力に表示される結果ディレクトリで `module-events.jsonl` の `capture_complete` を確認する。Drive のときは両端末を終了し、第1端末を `bench:=drive drive:=true`、第2端末を `bash scripts/run-module.sh drive example` に変更する。同じ環境を読み込んだ第3端末から唯一のシナリオ発行元として次を実行する。

```bash
ros2 topic pub -r 10 /bench/scenario std_msgs/msg/String '{"data": "{\"kind\":\"drive\",\"linear_mps\":0.06,\"angular_radps\":0.0}"}'
```

Ctrl+Cで指令を止め、`ros2 topic echo /virtual/internal_drive` でゼロ速度へ戻ることを確認する。GUIから起動するときは既存の担当プリセットを選ぶ。[担当別ベンチ](MODULE_BENCH.md)

## 担当者が編集する場所

| 担当 | 入口 | 担当する実装 |
|---|---|---|
| Main | `cansat/development/src/MainScaffold.cpp` の `update` | ENUへの変換、BASICのFSM、ゴール判定、v/ω、センサー異常・復旧。 |
| Drive | `cansat/development/src/DriveScaffold.cpp` の `update` | 差動運動学、エンコーダー、飽和・加減速、異常停止、任意のPI/PID。仮想速度出力には `simulated_twist` を使う。 |
| Camera | `cansat/development/src/CameraScaffold.cpp` の `update` | ID別状態、左右画像保持、保存ACK、再送、FIFO。長時間I/Oを制御ループに置かない。 |
| Vision | [Virtual Bench](VIRTUAL_BENCH.md) | 既存の左右画像/CameraInfo、IMU、TF、Clockと仮想同期ペアを利用。別ドメインでセンサーのみ再生。校正、視差、点群、SLAMは担当。 |
| 地上局 | [読取専用の仮想イベント接続](RELEASE_CHECKLIST.md#地上局) | `/bench/events` と結果JSONLの監視。既存シリアル通信と仮想ファイルは別経路。 |

担当名は以下の `main` を `drive` または `camera` に変更する。ベンチを起動する端末と同じROSドメイン・RMWを使う。

```bash
bash scripts/build-module.sh main
bash scripts/test-module.sh main
source scripts/sim-environment.sh
ino_sim_wait
bash scripts/run-module.sh main
```

`run-module.sh ROLE` は担当者の `update()` を実行する。配布時点では `NotImplemented` で、出力は無効。 `example` と `combined-example` は接続確認用の固定処理で、担当の `update()` は実行しない。

`test-module.sh ROLE` は担当CPPの異常入力時の出力、共通出力の既定値と安全ゲート、接続確認Exampleを試験する。担当の動作試験は `cansat/development/tests/ROLE_smoke.cpp` の `main()` に追加する。例えばMainは鮮度のある入力と指定ゴールからの指令、Driveは速度上限と欠損時の出力、CameraはID照合と不正ペア拒否を担当コードの期待値で検査する。担当実装の成功を `NotImplemented` と比較する試験は不要。

## Main・Driveが待たずに実装するための入力

- **Main** のGNSSはGazebo NavSat `/ground/gnss` が既定。仮想原点はWGS84の (30.4°, 130.9°, 0 m)、Gazebo ENU。実地測位・受信機ノイズの校正は含まない。Gazebo IMUとGNSSは取得時刻と受信時刻を持つ。 `main-fixture.json` を指定したときだけ固定GNSS（`ManualFixture`、取得時刻なし）に置き換わる。Ground Truth `/ground_truth/odom` は評価用。
- **ゴール**はベンチ起動引数 `bench_goal:=30.400020,130.900010,0` の順に緯度deg、経度deg、楕円体高mで指定する。未指定時は明示fixtureの `goal_wgs84` を使い、それも無ければ `MainInputs.goal` は空。ゴール到達は担当コードで判定する。
- **Main状態入力**の `drive.valid` はベンチ経由の速度指令を観測したかを示す。速度は指令値。実測速度・物理展開・故障情報はベンチから未取得のため空。 `camera.valid` はベンチから受信した状態で、 `latest`、 `free_slots`、 `ready`、Mock地上局の `station_received` を利用できる。
- **Drive** の `DriveInputs.settings` は制御要求がなくても受信できる。既定モデルの履帯中心間距離は0.227 m、仮想v/ω上限は0.2 m/s・0.5 rad/s。 `simulated_odometry_radius_m` は履帯高の半分で既定0.030 m。実機の駆動輪半径 `radius_m`、減速比、PPR、カウント、駆動軸回転は未設定。
- **履帯データ**はJettyの左右 `TrackController` の `limitedVelocity` と積算移動量を `encoder.simulated_tracks` に格納する。 `equivalent_radps` はこの速度と仮想オドメトリ半径から求めた換算値。 `encoder.odometry_mps` は別のTrackedVehicle車体オドメトリ。どちらも駆動軸計測や滑りの実測には使わない。

## Mainの出力

`in.makeDriveCommand(v, omega)` をそのtickで呼ぶと、現在のセッション、連番、単調時刻と既定300 msが入る。走行は `MissionState::Driving`、 `diagnostic == Error::None`、新しい指令、release/landing fixture、論理展開、鮮度のあるIMU・姿勢・GNSSが揃ったときに許可される。

`out.stop_request = ino::Stop::Normal` で残存Drive要求を破棄し、ゼロを発行する。 `Safe`、 `Emergency`、 `Finished` は停止をラッチする。今回のベンチに途中解除APIはない。走行中に入力を失うと `input_lost` を報告しゼロにする。期限切れ・別boot・重複・時計異常では既存の下流ゲートも引き続き有効。 `out.capture` は正の新規IDと1〜15000 msの期限を使用し、 `out.deploy` はrelease/landingの明示確認と有効期限を必要とする。物理展開は行わない。

## 両Externalでの接続確認

接続確認用のMain Exampleが論理展開を要求し、短い固定速度パルスを送って通常停止する。航法アルゴリズムは使わない。

```bash
# 第1端末
export ROS_DOMAIN_ID=67
bash ros2_ws/src/ino_mission_sim/scripts/start-virtual.sh bench:=main \
  bench_set:=drive=external drive:=true bench_external_deploy:=true camera_fps:=2 \
  bench_goal:=30.400020,130.900010,0 \
  bench_manual_sensors:="$PWD/examples/module_adapters/mechanism-fixture.json"
# 第2・第3端末で共通
export ROS_DOMAIN_ID=67
source scripts/sim-environment.sh
ino_sim_wait
# 第2端末
bash scripts/run-module.sh drive example
# 第3端末
bash scripts/run-module.sh main combined-example
```

別端末で `ros2 topic echo /virtual/internal_drive` と `/bench/events` を観測する。 `configuration` でMainとDriveが `external`、 `sensors` で `gazebo_navsat` と指定ゴール、 `drive_request` で左右履帯と設定、 `stop` で `normal`、最終速度でゼロを確認する。

## Cameraの独立試験

`bench:=camera bench_set:=station=mock` を起動し、 `bash scripts/test-module.sh camera`、 `bash scripts/run-module.sh camera example` を使う。同一ROSドメインから撮影要求を1回発行する。

```bash
ros2 topic pub --once /bench/scenario std_msgs/msg/String '{"data": "{\"kind\":\"capture\"}"}'
```

 `CameraInputs.pair` は左右ID、取得時刻、幅・高さ、形式、ファイル長、読取専用 `resource->readEncoded()` を提供する。ペアを保持するときは `CameraOutputs.result` で同じIDを `Held` にする。 `status` で受付、取得、保持、失敗、Mock受信を確認する。保存されたCameraInfo CDRは結果ディレクトリにある。Mock受信確認は保存済みファイルを対象とし、本番地上局の永続化ACKは未実装。

## 別PCでの確認手順

1. `bash scripts/doctor.sh --ros-only`、3担当の `test-module.sh`、上記の両ExternalとCameraの確認を行う。
2. 二重発行元、Driveプロセス停止・再起動、Gazebo pause/resetでゼロに戻り、新規指令を送って初めて再開することを確認する。MainのGNSS無しを試す場合は固定fixtureを指定せず `disable:=/ground/gnss` を追加する。
3. Module Test Lab v18の `drop_drive_ack`、 `delay_drive_ack`、 `duplicate_cmd` は仮想ベンチでも `bench_fault:=名前` で試せる。仮想ベンチ専用の `stale_cmd` は期限切れ指令を再現する。欠損・遅延・期限切れで速度が出ず、重複IDで二重実行しないことを確認する。Cameraには `camera_right_missing` と `wifi_down` が使える。
4. commit、ROS/Gazebo/RMW、domain、 `environment.txt`、 `module-events.jsonl`、速度ログと合否を共有する。

12月11日までに担当コードの基本動作、12月15日までに結合、12月18日までに異常試験・予備動画とリハーサル。12月19日のBASIC走行と局所点群はそれぞれ独立したデモでもよい。共通型を変更するときは版・互換性・試験をPRに記録する。

[SDK v1.0の互換性・試験証跡・配布判定](INO_SDK_VERIFICATION.md)

担当者向けの.cpp編集、入力の扱い、練習問題は[開発ガイド](../development/README.md)を参照。ヘッダーに宣言、対応する.cppに実装を置く。
