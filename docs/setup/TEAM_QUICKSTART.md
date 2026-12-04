# 担当者向け 開発開始ガイド

WindowsはWSL2 / WSLg、Macは[Ubuntu仮想マシン](MAC_SETUP.md)、Linuxは直接導入でUbuntu 26.04を使用します。Ubuntuのホームにcloneし、担当者のブランチを作成します。標準構成はROS 2 Lyrical / Gazebo Jetty / Zenohです。

```bash
git clone https://github.com/CanSat-INO/INO.git
cd INO
git switch --detach ed8e00557cccc46ef6dccdeaa3b931c413157445
git rev-parse HEAD  # ed8e00557cccc46ef6dccdeaa3b931c413157445 と照合
git switch -c feature/my-module
bash scripts/setup.sh
bash scripts/doctor.sh
```

別PCでの新規導入は未検証です。エラー時は端末に表示された診断結果と使用したOS・ROSバージョンを記録してください。
上のSHAはB1 #73・B3 #79・CAN #77を含む、今回の実行版です。資料更新はこのSHAより後のため、最新の配布資料と合わせて利用してください。別の版へ更新する場合は[バックアップ・復帰手順](RELEASE_CHECKLIST.md#手動更新と復帰)に従います。

描画が厳しい場合は初回セットアップを `bash scripts/setup.sh --light-dev` に置き換え、`bash scripts/doctor.sh --light-dev` で確認します。GUIが開かない場合は以下のCLIを使います。

| 機能 | フル構成 | 軽量構成 |
|---|---|---|
| Lab、プロジェクト、実験記録、CSV解析 | 利用可能 | 利用可能 |
| 担当C++ビルド、数値試験CLI・GUI、Lab内の仮想通信（v18） | 利用可能 | 利用可能 |
| ROS 2 / Zenohの外部接続、Gazebo、RViz2、保存点群のROS再生 | 必要な依存を導入 | 対象外。別途ROS等の導入が必要 |
| 地上局Web | Node.jsを別途導入 | Node.jsを別途導入 |

導入済みと動作確認済みは異なります。環境別の未検証事項は[チェックリスト](RELEASE_CHECKLIST.md)を参照してください。

## 地上局・統合試験

地上局は `ground_station/` を編集し、同フォルダーで `npm ci` と `npm run dev` を実行します。Node.jsは別途必要です。[仮想地上局の起動と結果](RELEASE_CHECKLIST.md#地上局)を参照してください。統合試験はLabの「Gazebo 通し試験」から標準フィールド・Reference Main・Mock Drive/Cameraを起動できます。[操作と結果](../../tools/module_test_lab/README_HYBRID_TRIAL_JA.md)を参照してください。既存の「仮想センサー単独（外部ROS接続）」も利用できます。Gazeboが使えないときは数値試験と保存済みCSVを使います。竹崎、通し試験へのExternal、実機と初期条件以外は未検証です。

プロジェクト作成・切替、実験保存、ZIP出力・取込みは[プロジェクトの使い方](../../tools/module_test_lab/README_PROJECTS_JA.md)と[ZIP共有](../../tools/module_test_lab/README_GIT_ZIP_JA.md)を参照。GitHub共有は画面の公開範囲・認証・明示同意を確認し、使えない場合はZIPで共有します。

CAN担当向けの[日本語ガイド](../../interfaces/can/TEAM_GUIDE_JA.md)は #77 によりmainへ統合済みです。記載のSTEP 13モデルとDBCは合意前のオフライン試作で、実機出力には使いません。

CAN CIのPython 3.12はそのジョブで選んだバージョンです。Ubuntu 26.04のPython 3.14.4と `cantools==45.3.0` の隔離venvでも、#76のDBC検証、オフライン6試験とCLI、および生成C/C++のスモーク試験に成功しました。これは実機や他のPython環境の保証ではありません。

## Main

`cansat/development/src/MainScaffold.cpp` の `update()` を編集します。配布時はTODOです。

```bash
bash scripts/build-module.sh main
bash scripts/test-module.sh main
/usr/bin/python3 tools/sim_trials/run.py --scenario crane --controller sdk --seed 27 --out /tmp/ino-main-trial
```

`result.json` の検知時刻・遅延と `events.csv` の状態遷移を確認します。`sensors.csv` は担当コードへの入力、`ground_truth.json` は試験後の評価用です。起動先が既にあるときは別の `--out` を指定します。走行指令を含むExternal接続は [SDKガイド](INO_SDK.md#両externalでの接続確認) を使います。

## Drive

`cansat/development/src/DriveScaffold.cpp` の `update()` を編集します。

```bash
bash scripts/build-module.sh drive
bash scripts/test-module.sh drive
```

[SDKガイド](INO_SDK.md#12月4日までの疎通確認) のDriveベンチとExampleを起動し、並進・角速度指令、左右仮想履帯値、指令停止後のゼロ速度を確認します。Exampleは接続確認用です。実機エンコーダーのPPR・駆動軸カウントは未確定です。

## Camera

`cansat/development/src/CameraScaffold.cpp` の `update()` を編集します。

```bash
bash scripts/build-module.sh camera
bash scripts/test-module.sh camera
```

[Camera独立試験](INO_SDK.md#cameraの独立試験) の手順でベンチとExampleを起動し、撮影要求、左右画像、Capture ID、保持状態、Mock地上局の受信を確認します。Mock受信は実機地上局の保存ACKではありません。

## Vision

[仮想センサーベンチ](VIRTUAL_BENCH.md) を起動し、`/raw/left/image`、`/raw/right/image` と左右の `camera_info`、IMU、TF、Clockを利用します。Vision担当は自分の独立ROS 2ワークスペースの `src/` 以下でコードを作成・編集し、そのワークスペースで `colcon build`、`source install/setup.bash` の後にノードを起動します。ROSトピックの受信と出力画像・点群・ログを確認します。画像受信にはsensor-data QoSを使用します。校正、視差、点群、SLAMはVision担当が実装します。

カメラ取り付けの比較はModule Test Labの「Gazebo カメラ試験」から設定できます。PR #71ではLyrical環境で3ケースが完走し、点群777・777・837点を保存、Gazeboなしの再生でROS購読側が777点を受信しました。その保存結果を用い、同じPCのUbuntu 26.04でLabの比較棒グラフとRVizの保存点群の再表示を目視確認しました。ライブ点群は利用者が目視確認済みです。時刻警告の原因と長時間安定性、別PCは未検証です。

## 共通の確認

- ベンチと外部端末は同じ `ROS_DOMAIN_ID` を使い、外部端末では `source scripts/sim-environment.sh` と `ino_sim_wait` を実行します。
- ビルドで `Clock skew detected` が出た場合は結果を確定せず、WSLとホストの時刻を確認してから再ビルドします。時刻異常はZenohの通信にも影響する場合があります。
- `NotImplemented` は担当コードの未実装状態です。接続Exampleと担当コードの結果を区別します。
- 試験終了時はCtrl+Cで停止し、結果ディレクトリの `module-events.jsonl`、ログ、画像を確認します。停止できない場合は再起動前に実行中の自分のプロセスを確認します。
- 詳しい入力、利用可能な状態、期限切れ・センサー途絶時の停止条件は [SDK開発ガイド](INO_SDK.md) と [担当者別試験](MODULE_BENCH.md) にあります。

担当者向けの.cpp編集、入力の扱い、練習問題は[開発ガイド](../development/README.md)を参照。ヘッダーに宣言、対応する.cppに実装を置く。
