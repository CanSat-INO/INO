# INØ SDK v1.0 配布判定

基点は 2026-11-30 取得の `origin/main` (`e03846d940d9cafdfd918720872f1b1961ea3945`)。同梱設計の基準と一致した。実装は `codex/ino-sdk-v1`。

## 設計合意との対応

| STEP | 実装・既存機能 | 後続作業 |
|---|---|---|
| 01 共通基盤 | ROS非依存C++17を `interfaces/include/ino` に配置。既存Scaffoldにupdateを追加。 | PlatformIOの実機プロジェクトからの組み込みと検証。REGULUS RTOSのドライバーは参考。 |
| 02 Drive契約 | v/ω、期限、状態・展開イベントを別型で提供。 | 機構の物理確認と独立ドライバー。 |
| 03 Drive実装境界 | 左右count/速度、DriveSettings、速度出力前のゲート、出力無しのTemplate。 | 変換・差動運動学・PI/PID・キャリブレーション値。 |
| 04 センサー | 個別SampleMeta、WGS84→ENU、IMU、姿勢、仮想オドメトリ、固定GNSSを識別。 | 物理モデルGNSS、左右encoderと磁気・気圧・電源の仮想化。 |
| 05 Main | Basicを初期Modeとして定義、全FSM状態型、Mainのゴール・センサー入力。 | ゴール判定、FSM、復旧、Stop and Go、他Mode。 |
| 06 Camera/Vision/GS | 既存同期ペア・保持枠・PNG/CDR、画像ハンドル、既存GS読取専用とVision素材。 | FIFO、校正ID/実転送・永続化ACK、点群、VO/SLAM。 |
| 07 通信 | 仮想JSONの拡張、明示的なJSON→内部IPCの変換、monotonic期限・bootと連番。 | 実CAN/TWELITE/Wi-Fiのフレーム、受信側とのセッション確立、ACKと再送契約。 |
| 08 試験環境 | v18の遅延・欠損・重複シナリオを既存pytestで回帰。常駐workerはv8.2/v10の逐次試験と独立。既存Preset、Test Lab、SIL、起動スクリプトを利用。 | v18障害シナリオとライブの統合注入。 |
| 09 安全 | Gateは出力前に有限値・範囲・セッション・時刻と走行許可を確認。時刻逆行で保留、緊急停止は明示解除。同一ミッションの完走後は停止。 | 実機watchdog、NVS起動照合、電装保護、モード別の障害対応。 |
| 10 配布 | 担当別build/test/run、軽量CI、[Quick Start](INO_SDK.md)、既存短命Exampleを保持。 | 別PCによる追試、P1の動画とP2の物理確認。 |

## 仮想走行の安全境界

同一Linuxホストの単調時計を共有する。Benchの発行時刻、Bench boot ID、Adapterのローカルboot ID、ROS発行元、受信側の起動・リセット以降かを照合する。連番は増加のみ。wrapまで継続せず新しいセッションを必要とする。発行後250 ms以内かつ未消費の仮想Drive IDだけをBenchが受理する。SDK上限は300 ms、既存の下流速度ゲートは350 ms。Heartbeatは走行期限に関与しない。制御IPCは1要求だけ保留し、期限超過・切断・プロセス異常時は下流の期限で停止する。ROS時刻停止または逆行を検出するとAdapterは保留入力を捨てる。

Drive単独ベンチは仮想シナリオの明示指令で動作する。Main Templateの仮想走行は release/landing fixture と論理展開を必要とする。仮想の運動許可・速度上限を実機へ転用する前提はない。物理側は走行可否を確認できるハードウェア構成と通信相手が決まるまで無効。時計の同期が証明できない分散構成ではSDKゲートを開かない。複数発行元の検出にはROS graphの発見時間が含まれる。

## 証跡 2026-11-30

- ベースラインは Ubuntu 24.04 のCMake/CTest 3件成功。SDK追加後は CTest 5件成功。Main/Drive/Cameraの担当別 `scripts/test-module.sh` を両Ubuntu環境で実行。
- Ubuntu 26.04.1 / Python 3.14.4 / ROS Lyrical / Gazebo Sim 10.5.0 / `rmw_zenoh_cpp`。同一PCのWSL2。 `scripts/doctor.sh --ros-only` 成功。
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -ra` は398件成功、18件skip、102 subtests成功。skipは別配布ZIP・リリース時のインストーラー試験。24.04のシステムPythonにはPySide6が無く、正式環境の既存venvで実行。
- T06 Main（`9f7be43`、domain 171、Main Example / Camera Mock）。 `capture_complete` と `image_retained` ともにID 1、snapshot `0_800000000`。Linuxログ `/tmp/ino-sdk-live-main.ofmrsE`。
- Drive（`9f7be43`、domain 172、Drive Example / Main Mock）。出力 `/virtual/internal_drive` で 0.06 m/s、シナリオ停止から313 msでゼロを観測。別発行元を追加すると継続指令中もゼロ、発行元が1つに戻り新規指令で再開。Linuxログ `/tmp/ino-sdk-live-drive.i8CefG`。ROS購読時点の遅延を含む。Gazeboの実速度や停止距離は測っていない。
- Drive pause/reset（`202f10b`、domain 173）。Gazeboをpause中、送信継続でもゼロ。resume後は新規送信がなければゼロを維持。time-only reset（観測 2.754 s → 0.000 s）後も新規指令までゼロ。Linuxログ `/tmp/ino-sdk-live-reset.MWIkf8`。
- 初回Main試験はシミュレーター負荷時に25 ms同期IPCがタイムアウトした。IPCを非同期に修正し再試験で取得。Zenohの `unknown expr_id` と、追加試験で500 ms超のHLC時刻差警告を記録。今回の停止判定は単調時計を使用。高負荷とRTFの許容範囲は未評価。

| 試験 | 判定 |
|---|---|
| T01 | CTest/pytest PASS。今回のPlatformIOとGitHub Actions結果は別途確認。 |
| T02–T05 | PASS。出力無し、日付変更線を含むENU、異なる時計、非有限値、同一プロセスの状態保持。 |
| T06 | PASS。正式環境でMain/Drive担当別疎通。 |
| T07 | SDK単体で300 ms境界、ライブで送信停止後のゼロ。Heartbeatはゲートに延命経路無し。 |
| T08 | SDK/workerで古い発行時刻、別boot、重複、未来時刻。再起動や再接続の網羅的なライブ試験は未実施。 |
| T09 | PASS。二重発行元、実Gazeboのpause/resume・時刻reset、新規指令までゼロを確認。 |
| T10 | PASS。設定欠落、無許可・緊急停止ラッチをホスト検証。実機I/Oは未接続。 |
| T11–T14 | NOT_RUN。担当コードのBASIC、左右運動学、実航法センサー喪失、両External結合。 |
| T15–T19 | T06で同期ペア1組を取得。校正照合、点群、バッファ・転送試験、Stop and Go・SLAMは未評価。 |
| T20 | NOT_RUN。別PC。 |
| T21 | NOT_RUN。物理Codec、電装、NVS、実機停止距離。 |

P0は担当者の開発着手用に条件付き。別PCと残りの障害シナリオ、ESP32上の組み込みは未確認。P1の12/19向け成果は担当アルゴリズムと結合試験が必要。P2の未確定項目はモーター・MCU、PPR/CPR、減速比、有効半径、ピン、停止方式、カメラ/FIFO、無線設定、屋外・電源断試験、規則確認。

## PR #62 追補 — 担当者別開発

| 範囲 | 実装・確認 | 配布時の制約 |
|---|---|---|
| P0 Main | Gazebo NavSatの緯経度・高度・取得時刻、既定の固定fixture分離、ゴール指定、ベンチDrive・Camera状態を受信。Mainの撮影、論理展開、通常・異常停止を接続。 | `DriveStatus.valid` はベンチの出力観測。駆動輪の実速度・障害診断・物理展開確認は未取得。 |
| P0 Drive | コマンドがない状態でも仮想設定・オドメトリを受信。Main発行時刻・送受信boot・連番・期限と、Drive返答の要求ID・発行時刻を照合。 | 独立350 msゲートは維持。SDK Mainの期限を超えて下流への出力許可を更新しない。 |
| P1 左右履帯 | Jetty TrackControllerから左右のベルト速度・積算移動量を取得。仮想等価半径0.030 mによる換算rad/s。 | 履帯リンクは固定結合。回転関節、駆動軸計測、カウント、実機PPRと駆動輪半径は未設定。 |
| P1 Camera | 通常の同期ペアを開き、取得・保持とMock地上局の受信通知を確認。 | Mockはローカルファイルを参照。本番保存ACK、カメラ実機校正、FIFOは未実装。 |
| P1 異常注入 | v18由来の欠損・遅延・重複と期限切れを同じbench v1経路で選択可能。 | オフラインv18のパケットとROSの通信契約は別。全シナリオのライブ追試は未完了。 |

左右の積算値と速度はJetty `TrackController` のモデル内部出力。仮想オドメトリ半径は `TrackedVehicle` が履帯高から使う値。駆動軸や地面に対する実測を表さない。[TrackControllerソース](https://raw.githubusercontent.com/gazebosim/gz-sim/gz-sim10/src/systems/track_controller/TrackController.cc) · [TrackedVehicleソース](https://raw.githubusercontent.com/gazebosim/gz-sim/gz-sim10/src/systems/tracked_vehicle/TrackedVehicle.cc)

### 追補の試験証跡

- Ubuntu 26.04 / ROS 2 Lyrical / Gazebo Jetty 10.5.0 / rmw_zenoh_cpp。同一PCのWSL2。
- ドメイン174（`e869a9c`）でMain・Drive両ExternalとGazebo GNSSを確認。GNSS 17測位、異なる緯経度11地点。ゴール指定、論理展開、Drive受理、通常停止を観測。
- ドメイン175（`28498b5`）でCamera External・Main Mock・地上局Mock。同期ペアID 1、取得時刻0.476 sim秒、保持、Mock受信を確認。
- ドメイン176（`2397d65`）の再試行は有効なDrive要求が1件に留まり、水平位置変化を確認できなかった。Zenoh HLC時刻差警告を記録。接続確認Exampleの固定パルスをDrive応答観測に連動させ、開始後の最大5秒を設けた。ゲートの期限は維持した。
- ドメイン177（`cd5417c`）の再試行でGNSS 29測位、Drive要求10件、正の左右履帯速度記録10件、非ゼロ速度出力7件、通常停止後のゼロ維持を確認。カメラ負荷を抑えるため `camera_fps:=2` を指定。
- ドメイン179（`c8f632e`）で通信epochを厳密にした版を確認。GNSS 30測位、Drive要求17件、正の左右履帯速度記録26件、非ゼロ出力15件、通常停止後のゼロ維持。
- ドメイン178（`cd5417c`）の `delay_drive_ack` で失効した応答2件を拒否し、観測した22出力がすべてゼロ。
- ドメイン180（`c8f632e`）でDriveプロセス停止・再起動を追試。無指令でゼロを維持し、新規指令で再開。二重発行元の追加でゼロに戻り、単一発行元と新規指令で再開。
- ホストCTestで通常停止につながるMain出力、GNSS欠損・失効、新しいbench boot、連番維持を確認。既存テストの古い発行時刻、重複ID、時計巻戻りも維持。
- 以前のライブ試験で発行元重複とGazebo時計のpause/resetを確認済み。追補について別PC、運転中の実センサー途絶、全障害ケースでの再起動・再接続は未検証。[追試手順](INO_SDK.md#別pcでの確認手順)

追補後のP0は担当アルゴリズム開発用に条件付き配布。P1は仮想接続の動作を確認し、実際の担当アルゴリズムの結合は未検証。P2は物理通信・校正・駆動部品等の未確定仕様を維持する。
