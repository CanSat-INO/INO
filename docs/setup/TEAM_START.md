# 今日の担当開発を始める

班長が告知した**先行開発の開始SHA（40桁）**を全員で使います。#87・#91・#92・#93を含む開発候補です。正式配布SHAはmainへの統合後に確定します。

## 最初の一回

Ubuntu 26.04（WindowsはWSL2）で、新しいフォルダを使います。次の `START_SHA` に班長の告知値を入れ、`feature/drive-first` を自分の担当名に替えてください。作業中のcloneと実験データは元の場所に置けます。

```bash
git clone https://github.com/CanSat-INO/INO.git ~/INO-team-dev
cd ~/INO-team-dev
START_SHA=班長が告知した40桁のSHA
git switch -c feature/drive-first "$START_SHA"
git rev-parse HEAD
bash scripts/setup.sh --light-dev
bash scripts/doctor.sh --light-dev
```

表示したHEADを班長のSHAと照合します。PCのC++試験は軽量構成で開始できます。Gazebo・Vision・ROS担当ベンチを使う人は同じcloneで `bash scripts/setup.sh` と `bash scripts/doctor.sh` を実行します。[フル構成とGUI](TEAM_QUICKSTART.md)

## 最初に出す担当PR

| 担当 | 編集先・最初の課題 | PRに添える観測 |
|---|---|---|
| Main | [MainScaffold.cpp](../../cansat/development/src/MainScaffold.cpp)で、入力品質に応じた診断を一つ実装し、[Mainテスト](../../cansat/development/tests/main_smoke.cpp)に期待値を追加する。放出・着地・展開の確認は担当ロジックで扱う。 | 同一の古い・無効なGNSS入力に対する変更前後の診断と、走行・展開要求が出ていないこと。 |
| Drive | [DriveScaffold.cpp](../../cansat/development/src/DriveScaffold.cpp)の受理済み指令から左右目標を計算する処理を読み、旋回と設定上限超過を試す。[Driveテスト](../../cansat/development/tests/drive_smoke.cpp)に左右が異なる旋回の期待値を追加する。 | 仮の幅0.50 m、並進0.25 m/s、旋回0で左右とも0.25 m/s。期限切れ・欠損で有効な駆動出力が消えること。直進と期限切れは同梱テスト、旋回の期待値を提出する。PWMは未接続。 |
| Camera | [CameraScaffold.cpp](../../cansat/development/src/CameraScaffold.cpp)で要求IDと左右の取得結果を照合し、[Cameraテスト](../../cansat/development/tests/camera_smoke.cpp)に正常ペアと欠損ペアの期待値を追加する。 | 一致した左右がそろったときの `Held` とCapture ID。片側欠損・ID不一致を完了扱いしないこと。 |
| 画像処理 | [ino_vision](../../ros2_ws/src/ino_vision/README.md)で同じbagと校正設定を使ってBM・SGBMを比較する。初回のbag収録手順も同ガイドにある。 | bagの識別情報、フレーム、同一取得時刻の各点数と奥行き中央値。測距精度の評価は既知距離を用意して別途行う。 |
| 班長・地上局 | [CAN草案](../../interfaces/can/TEAM_GUIDE_JA.md)と[地上局](../../ground_station/INO_DEVELOPMENT.md)を起点に、1件のCapture IDが「要求→左右保持→地上局保存→保存応答」を通る期待ログをCamera担当と作る。 | 正常例と、保存失敗・重複・再送時に保持／解放する条件。現行ベンチのMock受信と実機の永続保存を区別して記録する。 |

## 自分のCPPが動いたことを確かめる

1. リポジトリ直下で `bash scripts/test-module.sh drive` を実行します。Mainは `main`、Cameraは `camera` に替えます。これが**編集後の再ビルドと担当テスト**です。未実装の初期状態でも異常入力テストは通ります。自分の新しい正常動作・診断の期待値をテストに先に足し、一度失敗することを確認してから担当CPPを実装し、同じコマンドで通します。
2. [担当別ベンチ](MODULE_BENCH.md)で対応する担当試験を起動し、もう一つの端末で同じROSドメインを設定します。`source scripts/sim-environment.sh`、`ino_sim_wait`、`bash scripts/run-module.sh drive template` の順です。編集したらこのプロセスを停止して手順1から再実行します。`run-module.sh` は直近のビルドを使います。`example` は接続例です。
3. 通し試験ではLabの「Gazebo 通し試験」で最初に **SDK Main＋Mock Drive/Camera** を選び、担当が準備できたらDrive・Cameraを一つずつ **External（担当CPP）** に切り替えます。既定のReference Mainは比較用です。初期のSDK Mainは `NotImplemented` で安全停止します。履歴で `controller-build.json` のソースハッシュ、`module-events.jsonl` の応答、`result.json` の結果を確認します。[CLIとGUIの手順](../../tools/hybrid_trials/README.md#担当cppを試す)
4. 同じCPPのESP32-S3向けビルドはPlatformIO環境で `pio run -d cansat/drive` です。担当に応じて末尾を `main` または `camera` に替えます。固定入力のファームウェアは起動時に担当CPPを呼び、診断をシリアル115200に出します。モーター、実センサー、CAN、画像転送の接続と実測は次の段階です。[C++とボード側の境界](../../cansat/development/README.md)

担当PRには **開始SHA・変更コミット・入力・期待値・実測出力・結果ファイルの場所** を記載します。先行開発版を使う間の担当PRの比較先は `codex/ino-team-start`。班長が正式配布を案内したら比較先を切り替えます。
