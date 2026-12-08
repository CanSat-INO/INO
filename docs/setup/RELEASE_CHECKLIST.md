# 班内統合版の配布と受入確認

先行開発の固定SHAで作業を始める場合は[班員の開始手順](TEAM_START.md)を使用します。

## 配布する版

- **コード基準**は `861a1fce0bcb0e9381cf0538e4c00c1ef5479c2d`（#82・#84の統合後）。
- **最終配布SHA**はこの資料を含むPRがmainにマージされてから確定する。班長はmainでそのコミットを確認し、コード基準を含むことと、担当CPP・本資料が取得できることを確認してから[告知文案](TEAM_ANNOUNCEMENT.md)へ完全なSHAを記入する。配布前のレビューでは資料PRのHEADを使う。
- 班員は[導入ガイド](TEAM_QUICKSTART.md)に従い、配布SHAを含む作業ツリーのバッチまたは `launch_ino.sh` から起動する。担当 branch の未コミット差分、プロジェクト・添付、実行フォルダ、SQLite記録は別途保持する。

## 今回の起動先と最小確認

| 目的 | WSL内のフォルダと起動先 |
|---|---|
| 統合コード確認 | Ubuntu-26.04 の `/home/chrik/CanSat-INO/ino-integrated-smoke-861a1fce`。HEADはコード基準SHA。リポジトリ直下の `bash tools/module_test_lab/launch_ino.sh` を使用。 |
| 資料PR #87 | Ubuntu 24.04 側の `/home/chrik/cansat_ino/.lab-team-onboarding`。branch `codex/integrated-team-onboarding`。 |
| 保持した既存作業 | Ubuntu 側の `/home/chrik/cansat_ino`（`3703a88`）と Ubuntu-26.04 側の `/home/chrik/CanSat-INO/INO`（`35cc7bc`）は担当変更あり。旧レビュー用 `.lab-usability-live`（`7b59be1`）などの既存 worktree もそのまま保持。 |

PR #87 の GitHub 上の比較先は `main` の `54f3b11430f73f334a2b07cef1846734bbaf8adc`（2026年12月8日確認）。追記前の PR HEAD は `3e7bab02457dd82c362c9181a66782b3d4b0d3f8` で、その親コミット兼比較先との分岐点が `80f30497337c7e0a38d6d36fc72061f6a5eb6115`。最終配布SHAは #87 のマージ後に確定する。

`start-module-test-lab.bat` は自身と同じフォルダの `camera-simu.ps1 -Action lab` を呼び、そのWSL側フォルダのLabを起動する。Windowsから開く場合は、確認用なら `\\wsl.localhost\Ubuntu-26.04\home\chrik\CanSat-INO\ino-integrated-smoke-861a1fce\start-module-test-lab.bat` が対応する入口。一般配布ではこのパスやレビュー用パスを固定せず、各自が確保した配布SHAのフォルダを使う。

### 最小確認の結果

#### 標準通し試験と空中再生

2026年12月7日、上記の統合コード確認用worktreeをUbuntu 26.04.1（WSL2 / WSLg）、ROS 2 Lyrical、Gazebo Jetty 10.5.0、`rmw_zenoh_cpp`で起動した。既存の依存とGUI用venvを利用し、隔離HOMEで `bash tools/module_test_lab/launch_ino.sh --legacy` を実行した。

1. GUIの「Gazebo 通し試験」で「Gazebo を表示」を有効にし、初期値の標準フィールド・Reference Main＋Mock Drive/Cameraで1回実行。放出高度0.5 m、上昇3秒、無風、Seed 27、ゴール東0.25 m。結果は `completed`（`controller finished and ground truth confirmed goal`）。最終引継ぎは `ground`、走行許可あり、左右3組の画像を保存した。
2. GUIの試験履歴から `result.json` を選択して本文を確認した。診断の `timing-summary.json` では実測のシミュレーション時間対実時間の比は約0.20。試験設定や大きな成果物はローカルに保存した。
3. 「Gazebo で数値飛行を再生」で83サンプルの空中再生完了を確認し、「停止」を押した後に再生が所有するプロセスグループの終了を確認した。

#### 引数なしの起動とプロジェクト内の履歴

2026年12月8日、同じコード基準SHA・Ubuntu 26.04.1のWSLg環境で既存GUI用venvを使い、別の隔離HOMEから `bash tools/module_test_lab/launch_ino.sh` を引数なしで起動した。ProjectHubの「＋ 新しいプロジェクトを作る」から試験用プロジェクトを「作成して開く →」で開き、ホームの「シミュレーション」にある「Gazebo 通し試験」へ進んだ。「履歴を更新」で保存済みの実行を表示し、`result.json` の `completed`、`bench-clock.csv`、`bench.log` をプレビューした。Labを閉じるとProjectHubへ戻った。

履歴には12月7日の標準通し試験結果のコピーを使用した。所有情報の設定は新しい隔離HOME内のコピーに限り、元ファイルのチェックサムが変わっていないことを確認した。通し試験の再実行は省略した。

Windowsバッチは参照先のコードを照合した。ゼロからの依存導入、別PC・Mac、実機、カメラ自動試験単体、手動走行、担当CPPへの変更は再試験していない。空中ライブ表示と実験記録・SQLiteの全面統合は後続。

## 旧版の再現・過去の検証

以下は旧配布候補と仮想ベンチの検証履歴。旧版を再現するときは既存作業ツリーと分け、旧SHAに含まれる資料を使う。

### 2026.12.04 配布候補

版 `2026.12.04-rc1`、実行版固定SHA `ed8e00557cccc46ef6dccdeaa3b931c413157445`。B1 #73、B3 #79、CAN #77、配布準備 #75・#78を含む。資料更新は実行版より後のため、配布時はこの資料と実行版SHAを併せて案内する。Mac VM・arm64・別PC・実GitHub共有・実機は未検証。竹崎、通し試験へのExternal、初期条件以外、長時間安定性も未検証。CANは合意前のオフライン試作で実機出力には使わない。

同一PCのUbuntu 26.04 / Lyrical / Jetty / Zenohで、独立clone・隔離HOMEからGUIの「Gazebo 通し試験」を初期条件で1回実行。標準フィールド、Reference Main、Mock Drive/Cameraで `completed`、独立真値によるゴール確認、左右各2枚の640×480画像、プロジェクト別履歴を確認した。完了後に試験用子プロセスが残っていないことを確認した。今回の完了試験では停止ボタンによる中断は未実施。#79では同じsupervisor経路の中断と子プロセス終了を確認しているが、今回のGUI停止操作とは区別する。

同一PC Ubuntu 26.04新規cloneでは、既存システム依存を再利用したvenv導入と軽量Lab診断、Main・Drive・CameraのC++試験、数値CLIを確認した。隔離HOMEの実画面でプロジェクト作成、数値試験、実験記録とCSV添付保存、終了・再起動後の記録表示、ZIP出力を確認。PR #71の保存結果をコピーして比較棒グラフとRVizの点群再表示を目視した。別の隔離HOMEでは保存点群再生中の終了確認でYesを選び、Lab所有の再生・RViz・Zenohプロセスが終了しプロジェクト選択画面へ戻ることを確認した。プロジェクトA・B間の実画面切替で、合成記録はAが1件、Bが0件と表示された。

ZIP取り込みは、二つの隔離HOMEで既存の自動試験を実行し、合成記録とCSV添付の一致、重複スキップ、異なるプロジェクトへの取り込み拒否とデータ保持を確認した。ZIP取込の実画面操作とゼロからのシステム依存導入は未検証。[手動受入チェックリスト](ACCEPTANCE_CHECKLIST.md)を参照。

## 手動更新と復帰

1. Labを終了し、プロジェクト・実験記録をZIPで別の場所に保存し、復元できることを確認する。未コミット変更も `git status` と差分で確認し、自分でコミットまたは別途バックアップする。Git管理外のデータも保存する。
2. 担当ブランチを強制更新しない。新しいディレクトリにcloneして配布担当が示すSHAを `git switch --detach SHA` で確認し、必要ならそこから新しい担当ブランチを作る。旧cloneとデータは残す。更新後に `bash scripts/setup.sh` と `bash scripts/doctor.sh` を実行する。
3. 復帰は旧cloneを使うか、別cloneで控えた旧SHAへ切り替える。プロジェクトデータはバックアップを別の場所へ復元し、既存データを上書きしない。スキーマ互換が不明な場合はコピーで確認する。

### トラブル時

WSL未導入は[導入手順](README.md)を参照し、既存ディストリビューションを削除しない。sudoはUbuntuユーザーのパスワード。clone失敗時はネット接続、URL、GitHubの権限・認証を確認する。GPUやWSLg/VM描画に問題があるときは軽量導入と数値CLIを使用する。時計の警告が出たらホストとUbuntuの時刻を記録し、結果を確定する前に再試験する。自動でOS設定や時計は変更しない。

## 最初の起動

1. Windows 11ではWSL2のUbuntu 26.04を選ぶ。Ubuntu内で作業ツリーを取得する。未公開の変更を試す場合は、それらを含む作業ツリーが必要。
2. リポジトリ直下で bash scripts/setup.sh --system-only を実行する。sudoが求められたらUbuntuのパスワードを入力する。
3. bash scripts/doctor.sh --ros-only を実行する。Test Lab用の環境も必要なら bash scripts/setup.sh を使う。
4. start-module-test-lab.bat または bash tools/module_test_lab/launch_ino.sh から「仮想センサー単独（外部ROS接続）」を開く。
5. 担当プリセットを選び、起動ログでROS_DOMAIN_IDと実験フォルダーを確認する。別端末では同じ ROS_DOMAIN_ID を設定してから source scripts/sim-environment.sh と ino_sim_wait を実行する。

[共通設定とトラブルシューティング](README.md) · [Main・Camera・DriveのC++接続](MODULE_BENCH.md) · [画像処理の独立ROSワークスペース](VIRTUAL_BENCH.md)

## Drive

bash scripts/verify-virtual-drive.sh で、仮想Mainから仮想CANを経由して外部C++ Driveを接続する。前後進・左右旋回を試し、Ground Truth と仮想エンコーダーの距離を別々に表示する。同じドメインで試験中の場合は別ドメインを INO_DRIVE_TEST_DOMAIN に指定する。

展開はMock Driveの論理試験。Mainから kind=deploy、release_confirmed=true、landing_confirmed=true の試験値を送る。初期状態は undeployed。deploying の後に deployed、または bench_fault:=deployment_failure で failed へ進む。機構の形状や動力の入力は変更しない。

## 地上局

地上局開発プリセットを起動して、仮想Mainから撮影を要求する。[撮影要求の例](MODULE_BENCH.md#最小の操作)

Node.js環境があるWSL内で、地上局ディレクトリーから以下を実行する。

~~~bash
npm ci
INO_VIRTUAL_UI=1 INO_VIRTUAL_RUN_DIR=/absolute/path/to/testlab/run npm run dev
~~~

ブラウザーで [仮想地上局](http://localhost:5173/?view=virtual) を開く。選択したフォルダーの module-events.jsonl から仮想センサー、テレメトリ、ミッション・モジュール状態、左右PNG、Capture ID、取得時刻と異常を表示する。状態は業務イベントが届いたときに表示する。APIとViteの開発用プロキシは同じPCで起動する。バックエンドはループバック限定の読取専用で、シリアルを開かない。点群・地図・本番通信形式の連携は対象外。イベントが4秒間更新されない場合は停止または更新待ちと表示する。再起動で結果フォルダーが変わる場合は、バックエンド起動時に指定したローカルのシンボリックリンクを次のフォルダーへ向けるか、そのフォルダーを指定してバックエンドを起動し直す。

## 録画データを使う

Liveセッションと同じROS_DOMAIN_IDを指定してセンサーだけを記録する。

~~~bash
bash scripts/sensor-bag.sh record /tmp/ino-sample
~~~

Ctrl+Cで記録を終了してLive試験を停止する。再生用の別端末では次の購読を開始する。

~~~bash
export ROS_DOMAIN_ID=76
source scripts/sim-environment.sh
ino_sim_wait
python3 examples/virtual_client/probe.py --replay --ros-args -p use_sim_time:=true
~~~

再生端末で bash scripts/sensor-bag.sh play /tmp/ino-sample を実行する。Playerは一時停止から始まる。購読端末と同じROS環境・ROS_DOMAIN_ID・RMWで、三つ目の端末から以下を実行する。

~~~bash
export ROS_DOMAIN_ID=76
source scripts/sim-environment.sh
ino_sim_wait
ros2 topic info /raw/left/image -v
ros2 service call /rosbag2_player/resume rosbag2_interfaces/srv/Resume '{}'
~~~

PublisherとSubscriberが1件ずつ見え、Reliableで適合していることを確認してから再開する。購読サンプルは左右画像と同時刻の左右CameraInfoが3組揃ったら件数を表示する。再生側が許可するのはセンサー・TF・Clockのみ。Gazeboを停止し、録画本体はGit外で共有する。

## 異常条件と証跡

- bench_fault:=camera_right_missing で保持枠へ入れる前に片側欠損を検出する。wifi_down で保持と仮想転送を分けて確認する。
- Cameraの保持枠は8件。Capture IDは正の単調増加整数。重複・逆順の要求は実行しない。
- 0.35秒の速度ゲートは単調増加する実時間を使う。複数発行元を検出すると、保持した指令も失効する。
- 生成された effective YAML、イベントJSONL、撮影PNG、Capture ID、起動ログ、MCAPは実験フォルダーと一緒に保管する。environment.txt にGitコミット、ROS_DISTRO、Gazebo版、起動引数が保存される。作業ツリーに未コミット変更がある場合は別途その差分を残す。

## 配布前の検証状況

Ubuntu 26.04.1 / Lyrical / Jetty 10.5.0 で doctor が通り、ROSパッケージ3件のcolconビルド、機体C++ひな形のCTest 3件、pytest 398件を確認。18件のスキップは別配布ZIPのインストーラー試験。

このWSL環境ではFast DDSのLOCALHOSTでGazeboを介さないROS 2別プロセス間通信もタイムアウトした。シミュレーターの起動だけで合格とせず、別ワークスペースの購読まで試す。検証では次節のループバック限定Zenohを使用した。

| Drive計測 | Jazzy / Harmonic | Lyrical / Jetty + Zenoh |
|---|---:|---:|
| 前進 Ground Truth / encoder | 0.2295 / 0.2262 m | 0.0666 / 0.0650 m |
| 後退 Ground Truth / encoder | 0.2297 / 0.2274 m | 0.1995 / 0.1992 m |
| 左旋回 Ground Truth | +0.8680 rad | +0.4585 rad |
| 右旋回 Ground Truth | −0.9311 rad | −0.6819 rad |

両試験とも指令途絶・複数発行元・重複解消後の古い指令拒否・新規指令での復帰を確認。各区間は壁時計で計測するため、負荷とシミュレーション時刻の進み方も距離に影響する。この測定だけで物理エンジン差を定量化できない。Lyrical試験ではZenohが500 msを超える時刻差を報告し、内部の時刻を置き換えるログも観測した。WSLの時刻やDDS設定は変更していない。

## 正式環境の実動結果

班内開発用初期版の正式対象は Ubuntu 26.04 / Lyrical / Jetty、仮想ベンチの標準RMWはループバック限定Zenoh。Fast DDS対応は必須としない。別PCでの確認は班員への配布後に行う。

- SLAMなしで、別colconワークスペースのサンプルが左右画像・CameraInfo・IMU・エンコーダー相当・TF・Clockを購読し、撮影に成功。JettyのWSLgウィンドウ生成とカメラのソフトウェア描画も確認。
- 外部MainとCameraのC++例に交換し、Capture ID 1の撮影・左右PNG保持・仮想転送通知を確認。Driveは既存の検証スクリプトで測定。
- 55.1 MiBのMCAPを記録後、Gazeboを終了して別ドメインで再生。左右画像各3件、CameraInfo左2件・右3件、IMU 22件、Clock 210件を外部ノードで受け、左右同時刻の3組を確認。制御Topicは再生対象外。
- Jettyの一時停止でClockが停止し、走行指令が失効した。再開後も新規指令まで停止を維持し、リセット時はClockの巻き戻りと停止を確認。
- Test LabのWSLg実ウィンドウで担当別試験の起動・停止を2回確認。地上局はWindows Edgeのヘッドレス実ブラウザーで、テストデータの状態・Capture ID時刻・異常・左右PNG描画を確認。今回、Jettyの実セッション2回をEdgeで確認し、仮想テレメトリ・センサー・展開状態、左右PNG、Capture IDと取得時刻、重複IDエラー、更新停止表示と別セッションへの再接続まで確認した。

## 班員向けの起動手順

リポジトリをLinuxのホーム配下へ取得し、初回は bash scripts/setup.sh と bash scripts/doctor.sh を実行する。sudo認証は依存導入時だけ必要。Test Labは bash tools/module_test_lab/launch_ino.sh を開き、「仮想センサー単独（外部ROS接続）」で担当プリセットを選ぶ。CLIでは bash ros2_ws/src/ino_mission_sim/scripts/start-virtual.sh bench:=all を使用する。

Lyricalで推奨する仮想ベンチのRMWはZenoh。仮想ベンチまたはバッグ再生を起動すると、そのコマンドがループバック限定ルーターを起動し、TCP待受を確認してから子プロセスを開始する。終了時は所有するルーターと子プロセスだけを止める。同じドメイン・ポートでの重複起動は拒否する。地上航法・降下など既存ランチャーの専用構成とは別。JazzyのRMW既定値は変更していない。

別端末ではシミュレーターと同じドメインで次を実行する。録画はライブと同じドメイン、再生とその購読側は既定の76を使う。既定の仮想ベンチは67。

~~~bash
export ROS_DOMAIN_ID=67
source scripts/sim-environment.sh
ino_sim_wait
ros2 topic list --no-daemon
~~~

TCP準備確認の後も、実際のTopic疎通は ros2 topic info /raw/left/image -v で確認する。ログはランチャーの起動ログと、ユーザーランタイム領域の ino-sim/domain-67/router.log にある。既存ルーターを使う場合は ZENOH_SESSION_CONFIG_URI を指定できる。別RMWを試す場合は全端末で同じ RMW_IMPLEMENTATION を明示する。Fast DDSはこのWSL環境のGazeboなしの最小別プロセス試験で受信がタイムアウトした。静的ループバックピアとUDP指定でも解消せず、OS・ネットワークの設定は変更していない。

## 時刻とステレオ整合性

Ubuntu 26.04.1で rmw_zenoh_cpp 0.10.6、zenoh-c 1.8.0 を確認。Jetty走行や一時停止試験のルーター・参加プロセスで、次の警告を観測した。

~~~
zenoh::net::routing::dispatcher::pubsub: Error treating timestamp for received Data (incoming timestamp from e0eb6efcf7008a1b15a1adc185e5f015 exceeding delta 500ms is rejected: 2026-11-27T10:31:48.577376206Z vs. now: 2026-11-27T10:31:47.020223979Z). Replace timestamp: Some(7712797080297598290/e0eb6efcf7008a1b15a1adc185e5f015)
~~~

Zenohのルーティング層がHLCの通信メタデータを付け替えた記録。ROSメッセージ内のheader.stampやGazeboの /clock とは区別する。WSL内では実時間と単調時計の関係が約1.69秒戻る瞬間を観測した。別の単発Windows–WSL測定ではWSL採時値はWindowsの呼出し前後の区間内にあった。時計補正の発生源やスリープ・復帰との因果関係、VO/SLAMやIMU融合精度への影響は未特定。ログを抑制していない。異常が続くセッションでは画像・IMU・TFの時刻と保存結果を確認し、検証結果を混ぜずに新規セッションで再計測する。

実測MCAPでは、画像・CameraInfoは各200 ms、IMUは20 msの中央値。画像の取得時刻（シミュレーション時刻）とbagの受信時刻（実時間）は異なる。左右画像と左右CameraInfoが同一時刻の29組では、最寄りIMUとの時刻差は最大0 ms。旧probeは左右画像3組とCameraInfo各1件以上で終了できたため、出力件数の一致を保証していなかった。今回のprobeは同じタイムスタンプ・解像度・各側のフレーム名と有効な焦点距離を持つ4点セットを3組確認する。再生の再試験では画像左右各4件、CameraInfo左右各3件のうち、時刻が一致する3組を確認した。再生の画像とCameraInfoはReliableで合わせ、購読Discoveryを確認してから再開する。

## Simulation Time基準のDrive計測

bash scripts/verify-virtual-drive.sh は各操作で /clock が2秒進むまで指令を送る。0.10 m/sまたは0.35 rad/sで、実測Simulation Time、Wall Time、RTF、Ground Truth、エンコーダー相当、旋回角、操作中の予期しないゼロ遷移を metrics.log に保存する。走行ゲートの0.35秒期限は実時間の単調時計のまま。これにより描画負荷と安全期限を分けて観測できる。

### 同一指令条件での比較

両環境で完走した2試行ずつを比較した。絶対距離の単位はm、旋回角はrad。

| 指標 | Jazzy / Harmonic 2試行 | Lyrical / Jetty + Zenoh 2試行 |
|---|---:|---:|
| 前進 Ground Truth | 0.1973 / 0.0609 | 0.1976 / 0.1976 |
| 前進 エンコーダー相当 | 0.1950 / 0.0616 | 0.2000 / 0.2000 |
| 後退 Ground Truth | 0.1981 / 0.1967 | 0.1987 / 0.1971 |
| 後退 エンコーダー相当 | 0.1944 / 0.1960 | 0.1936 / 0.1958 |
| 左旋回 | +0.6586 / +0.6606 | +0.6533 / +0.6579 |
| 右旋回 | −0.6619 / −0.6618 | −0.6544 / −0.6532 |
| 全操作の実測Simulation Time | 2.002–2.018 s | 2.000–2.010 s |
| 全操作のWall Time / RTF | 5.01–8.57 s / 0.234–0.403 | 5.94–11.91 s / 0.169–0.337 |

表の4試行は操作中のゼロ遷移0回、停止確認を含めると各6回。別の並行負荷下のLyrical再試行では、前進2回・後退6回の予期しないゼロ遷移を検出した。期限の延長はしていない。開始時の接続・指令処理遅延も実測区間に含まれるため、前進のばらつきを物理エンジン固有差とは判定しない。

## 既知の制約と今後の改善項目

- WSLの実時間巻き戻りとZenohの時刻警告は既知。記録で照合したステレオ・IMUの時刻整合は確認済み。VO/SLAM・IMU融合精度への影響と時計補正の発生源は未確認。
- 高負荷時の予期しない走行停止と定量走行値のばらつきは今後の改善項目。簡易履帯モデルの値は担当コードの動作確認に使い、実機性能や物理エンジン固有の性能差の根拠にはしない。
- Main・Camera・Driveの本番ひな形、物理的な分離・展開、本番通信、地上局の点群・地図連携は各担当の開発範囲。仮想通信と付属C++は接続確認用。Ground Truthは評価専用。
- 開発ログ、MCAP、ビルド成果物、ローカル設定、旧機体Arduino原本やバックアップは班内版のソース差分に含めない。
