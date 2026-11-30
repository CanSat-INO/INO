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
| Main | `cansat/development/include/MainScaffold.h` の `update` | ENUへの変換、BASICのFSM、ゴール判定、v/ω、センサー異常・復旧。 |
| Drive | `cansat/development/include/DriveScaffold.h` の `update` | 差動運動学、エンコーダー、飽和・加減速、異常停止、任意のPI/PID。仮想速度出力には `simulated_twist` を使う。 |
| Camera | `cansat/development/include/CameraScaffold.h` の `update` | ID別状態、左右画像保持、保存ACK、再送、FIFO。長時間I/Oを制御ループに置かない。 |
| Vision | [Virtual Bench](VIRTUAL_BENCH.md) | 既存の左右画像/CameraInfo、IMU、TF、Clockと仮想同期ペアを利用。別ドメインでセンサーのみ再生。校正、視差、点群、SLAMは担当。 |
| 地上局 | [読取専用の仮想イベント接続](RELEASE_CHECKLIST.md#地上局) | `/bench/events` と結果JSONLの監視。既存シリアル通信と仮想ファイルは別経路。 |

`bash scripts/test-module.sh main` で再ビルドと試験を行い、`bash scripts/run-module.sh main` でTemplateを起動する。担当名を `drive` または `camera` に変更できる。配布時点のTemplateは `NotImplemented` を返すため、速度、撮影・保持成功、展開は発行しない。付属Exampleは仮想ベンチ接続確認用。

Mainのロジックを固定入力から始める場合は、ベンチ起動引数に `bench_manual_sensors:=$PWD/examples/module_adapters/main-fixture.json` を追加する。GNSSとゴールは固定値で走行に追従しない。release/landingも仮想fixtureで、論理展開は既存Mock Driveで確認する。Gazebo IMUは取得時刻と単調時計での受信時刻を付ける。姿勢は提供された正規化可能なIMUクォータニオンを使用する。仮想encoderはオドメトリ速度で、生カウントや左右駆動軸速度は欠損のまま扱う。真値のTopicは評価専用。機体軸は前/左/上、地理変換はWGS84楕円体とENU。光学軸は右/下/前。

12月11日までに担当コードの基本動作、12月15日までに結合、12月18日までに異常試験・予備動画とリハーサル。12月19日のBASIC走行と局所点群はそれぞれ独立したデモでもよい。共通型を変更するときは版・互換性・試験をPRに記録する。

[SDK v1.0の互換性・試験証跡・配布判定](INO_SDK_VERIFICATION.md)
