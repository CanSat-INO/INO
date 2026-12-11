# 担当者向け 開発開始ガイド

WindowsはWSL2 / WSLg、Macは[Ubuntu仮想マシン](MAC_SETUP.md)、Linuxは直接導入でUbuntu 26.04を使用します。Ubuntuのホームにcloneし、担当者のブランチを作成します。標準構成はROS 2 Lyrical / Gazebo Jetty / Zenohです。

## 利用する版を選ぶ

最初の担当PRは[担当課題とPC試験](TEAM_START.md)から始めます。以下は班長が特定の配布SHAを指定して、全員で同じ版のLabを起動するときの手順です。

以前の統合試験で使ったコミットと確認内容は[配布と受入確認](RELEASE_CHECKLIST.md)に記録しています。

初めて導入する場合は、Ubuntu内で新しいフォルダを使います。以下の `配布SHA` を告知された完全なSHAに置き換えます。

```bash
git clone https://github.com/CanSat-INO/INO.git ~/INO-team
cd ~/INO-team
git fetch origin main
RELEASE_SHA=配布SHA
git switch -c feature/my-module "$RELEASE_SHA"
git rev-parse HEAD
bash scripts/setup.sh
bash scripts/doctor.sh
bash tools/module_test_lab/launch_ino.sh
```

`git rev-parse HEAD` が配布SHAと一致することを確認してから編集を始めます。Windowsのバッチを使う場合は、**同じフォルダ**の `start-module-test-lab.bat` を開きます。WSL内のcloneなら、例は `\\wsl.localhost\Ubuntu-26.04\home\ユーザー名\INO-team\start-module-test-lab.bat` です。バッチは同じフォルダの `camera-simu.ps1` を経由します。UNCパスに書かれたディストリビューションを選び、Ubuntu 26.04であることを確認して、そのフォルダのLabを起動します。Windowsドライブ上のcloneでは既定の `Ubuntu-26.04` で同じパスを解決します。

既に担当コードがある場合は、元のcloneで `git status --short --branch`、`git rev-parse HEAD`、`git worktree list` を確認し、別cloneか別worktreeに配布SHAを用意します。既存cloneから別worktreeを作る例です。ブランチ名と新規フォルダ名は担当に合わせて一意にします。

```bash
git fetch origin main
RELEASE_SHA=配布SHA
git worktree add -b feature/my-module-integrated ~/INO-team-integrated "$RELEASE_SHA"
cd ~/INO-team-integrated
git rev-parse HEAD
```

以降のセットアップとLab起動は新しいフォルダで行います。旧作業ツリー、Git管理外の実験成果物、プロジェクト・添付・SQLite記録を保持します。[手動更新と復帰](RELEASE_CHECKLIST.md#手動更新と復帰)を参照してください。開発用の隔離venvが必要なら、mainにある[WSL開発環境](../development/DEV_ENVIRONMENT_WSL.md)も使えます。

### 旧版の再現

`ed8e00557cccc46ef6dccdeaa3b931c413157445` は旧配布版の再現専用です。別cloneまたは別worktreeで固定し、そのコミットの資料を参照します。この版はScaffoldの処理がヘッダーにあります。

## 軽量構成で開発する

Gazeboの描画が厳しいPCでは、配布版のフォルダーを開いたUbuntu端末で次を実行します。WindowsでもこのブロックをUbuntu側で実行します。

```bash
bash scripts/setup.sh --light-dev
bash scripts/doctor.sh --light-dev
```

診断で `Ready` を確認し、[スタートガイドの手順4](TEAM_START.md#1-作業環境を入れる初回だけ)に戻ります。Main・Camera・Driveの最初のPC試験を実行でき、Cameraは同梱PNGを使えます。GazeboやROS接続が必要になった時点で、同じ作業フォルダーから `bash scripts/setup.sh` でフル構成を入れます。

| 機能 | フル構成 | 軽量構成 |
|---|---|---|
| Lab、プロジェクト、実験記録、CSV解析 | 利用可能 | 利用可能 |
| 担当C++ビルド、数値試験CLI・GUI、Lab内の仮想通信（v18） | 利用可能 | 利用可能 |
| ROS 2 / Zenohの外部接続、Gazebo、RViz2、保存点群のROS再生 | 必要な依存を導入 | 対象外。別途ROS等の導入が必要 |
| 地上局Web | Node.jsを別途導入 | Node.jsを別途導入 |

導入済みと動作確認済みは異なります。環境別の未検証事項は[チェックリスト](RELEASE_CHECKLIST.md)を参照してください。

## 地上局・統合試験

地上局は `ground_station/` を編集し、同フォルダーで `npm ci` と `npm run dev` を実行します。Node.jsは別途必要です。[仮想地上局の起動と結果](RELEASE_CHECKLIST.md#地上局)を参照してください。統合試験はLabの「Gazebo 通し試験」から標準フィールド・Reference Main・Mock Drive/Cameraを起動できます。[操作と結果](../../tools/module_test_lab/README_HYBRID_TRIAL_JA.md)を参照してください。既存の「仮想センサー単独（外部ROS接続）」も利用できます。Gazeboが使えないときは数値試験と保存済みCSVを使います。SDK MainとExternal Drive/Cameraの選択と結果確認は[担当CPPの接続手順](../../tools/hybrid_trials/README.md#担当cppを試す)を参照してください。

プロジェクト作成・切替、実験保存、ZIP出力・取込みは[プロジェクトの使い方](../../tools/module_test_lab/README_PROJECTS_JA.md)と[ZIP共有](../../tools/module_test_lab/README_GIT_ZIP_JA.md)を参照。GitHub共有は画面の公開範囲・認証・明示同意を確認し、使えない場合はZIPで共有します。

CAN担当向けの[日本語ガイド](../../interfaces/can/TEAM_GUIDE_JA.md)は #77 によりmainへ統合済みです。記載のSTEP 13モデルとDBCは合意前のオフライン試作で、実機出力には使いません。

CAN CIのPython 3.12はそのジョブで選んだバージョンです。Ubuntu 26.04のPython 3.14.4と `cantools==45.3.0` の隔離venvでも、#76のDBC検証、オフライン6試験とCLI、および生成C/C++のスモーク試験に成功しました。これは実機や他のPython環境の保証ではありません。

## 最初の試験と担当コード

- **統合版の確認**は「Gazebo 通し試験」→「Gazebo を表示」→「実行」です。完了後に履歴から `result.json` を選び、必要なら「成果物を開く」で外部表示します。「Gazebo で数値飛行を再生」を押し、再生を終えるには「停止」を押します。[標準条件・結果・異常時の確認](../../tools/module_test_lab/README_HYBRID_TRIAL_JA.md)
- **カメラ自動走行**は「Gazebo カメラ試験」→「試験条件」→「基本条件」の「撮影方式」で「停止後同時」または「停止後順次」を選び、「自動試験を Gazebo・RViz で表示」にチェックして「自動走行・撮影を開始」を押します。手動なら「手動走行・観察」を選び、走行ボタンを押し続け、離して停止します。「停止」で観察を終了します。[詳細とログ](../../tools/module_test_lab/README_CAMERA_SIM_JA.md)
- **数値試験**は「高速数値試験」→「Controller」で 「Reference Mission（参考アルゴリズム）」「Example（接続確認・落下／着地検知なし）」「SDK（担当者用）」から、参考処理・接続確認・担当Mainに応じて選び、「試験開始」。履歴と「PNG・CSV・結果・ログ」から `result.json`、CSV、ログを選び、「ファイルを開く」か「保存先を開く」で確認します。設定やシナリオは入力で、結果とログは実行で生成されます。
- **担当CPPの開発**は[Main](../development/MAIN_GUIDE.md)、[Drive](../development/DRIVE_GUIDE.md)、[Camera](../development/CAMERA_GUIDE.md)の順路で進めます。いずれも `test-module.sh` がビルドも行い、`run-module.sh` は既存の実行ファイルを起動します。標準通し試験は Reference Main＋Mock Drive/Camera を使い、担当CPPの編集はその構成に自動反映されません。

## Vision

画像処理担当は [ino_vision 開発ガイド](../../ros2_ws/src/ino_vision/README.md) から開始します。Gazeboまたは保存bagで左右画像を入力し、同じ取得時刻の視差と点群を確認します。

カメラ取り付けの比較はModule Test Labの「Gazebo カメラ試験」から設定できます。PR #71ではLyrical環境で3ケースが完走し、点群777・777・837点を保存、Gazeboなしの再生でROS購読側が777点を受信しました。その保存結果を用い、同じPCのUbuntu 26.04でLabの比較棒グラフとRVizの保存点群の再表示を目視確認しました。ライブ点群は利用者が目視確認済みです。時刻警告の原因と長時間安定性、別PCは未検証です。

## 共通の確認

- ベンチと外部端末は同じ `ROS_DOMAIN_ID` を使い、外部端末では `source scripts/sim-environment.sh` と `ino_sim_wait` を実行します。
- ビルドで `Clock skew detected` が出た場合は結果を確定せず、WSLとホストの時刻を確認してから再ビルドします。時刻異常はZenohの通信にも影響する場合があります。
- `NotImplemented` は担当コードの未実装状態です。接続Exampleと担当コードの結果を区別します。
- 試験終了時はCtrl+Cで停止し、結果ディレクトリの `module-events.jsonl`、ログ、画像を確認します。停止できない場合は再起動前に実行中の自分のプロセスを確認します。
- 詳しい入力、利用可能な状態、期限切れ・センサー途絶時の停止条件は [SDK開発ガイド](INO_SDK.md) と [担当者別試験](MODULE_BENCH.md) にあります。

担当者向けの.cpp編集、入力の扱い、練習問題は[開発ガイド](../development/README.md)を参照。ヘッダーに宣言、対応する.cppに実装を置く。
