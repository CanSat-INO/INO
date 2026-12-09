# 班員の開発スタートガイド

初日のゴールは、**自分のPCで担当の試験を1回動かし、結果を見つけること**です。機体や基板は使いません。

## 1. 作業環境を入れる（初回だけ）

1. **Ubuntu 26.04を用意する。** Windowsは[WSLの導入手順](README.md#1-wslubuntuを準備windows)、Macは[Ubuntu仮想マシンの手順](MAC_SETUP.md)を使います。Ubuntu 26.04のPCは次へ進みます。
2. **開発用フォルダーを作る。** Ubuntuの「端末」を開き、下の3行を実行します。最後の行の `配布SHA` は配布時に案内された版番号（40文字）、`drive-yourname` は自分の担当と名前に置き換えます。この「ブランチ」が自分用の編集場所です。

   ```bash
   git clone https://github.com/CanSat-INO/INO.git ~/INO-team
   cd ~/INO-team
   git switch -c feature/drive-yourname 配布SHA
   ```

3. **Test Labを入れる。** Windowsは同じ端末で `explorer.exe .` を実行し、開いたフォルダーの **setup-simulation.bat** をダブルクリックします。終了したら **check-simulation.bat** で環境を確認します。Mac・LinuxはUbuntuの同じフォルダーで `bash scripts/setup.sh`、次に `bash scripts/doctor.sh` を実行します。導入で困ったら、エラーの最初の行をシミュレーション担当に共有してください。[導入で困ったとき](TROUBLESHOOTING.md)
4. **Test Labを開く。** Windowsは **start-module-test-lab.bat** をダブルクリック。Mac・Linuxは `bash tools/module_test_lab/launch_ino.sh` で起動します。初めて開いたら① **「班のプロジェクトに参加」** を押します。**参加用リンクはSlackなどでシミュレーション担当に聞いてください。** ②リンクを貼り、③「プロジェクトを探す」を押します。候補が表示されたら案内された班を選び、「選択した共有プロジェクトに参加して開く」を押します。共有ファイルを渡された場合は、同じ画面の「受け取ったプロジェクト共有ファイルから参加…」を使います。次回からは一覧で同じ班のプロジェクトを選んで開けます。

![班のプロジェクトに参加し、リンクで探して選択した班を開く操作](images/project-start.png)

すでに作業中のフォルダーがある人は、[作業を残して配布版を開く手順](TEAM_QUICKSTART.md#利用する版を選ぶ)を使います。

## 2. リポジトリのどこを開くか

「リポジトリ」は班で共有するファイル一式です。たとえば撮影では、**Mainが撮影を頼む → Cameraが左右を撮る → 地上局が保存する**という流れになります。

| 場所 | 入っているもの・開くとき |
|---|---|
| [cansat/development](../../cansat/development/README.md) | 機体とPCで共用するC++。`src/` の担当名付き `Scaffold.cpp` に処理を書き、`include/` の同名の `.h` で入力・出力を確認します。`tests/` の担当名付き `_smoke.cpp` に試したい例を書きます。 |
| [cansat/main](../../cansat/main/src/main.cpp)・[drive](../../cansat/drive/src/main.cpp)・[camera](../../cansat/camera/src/main.cpp) | 各基板の入口は `src/main.cpp`。実機が届いたらセンサー、モーター、カメラの接続をここから始めます。 |
| [tools](../../tools/)・[ros2_ws/src](../../ros2_ws/src/) | Test Labの画面は `tools/module_test_lab/`、仮想センサーを使う数値試験は `tools/sim_trials/`。Gazeboの機体・カメラと画像処理は `ros2_ws/src/` にあります。 |
| [interfaces](../../interfaces/README.md)・[ground_station](../../ground_station/INO_DEVELOPMENT.md) | 前者は担当間で渡す指令・撮影ID・状態の取り決め。後者は地上局の受信・保存・表示です。 |

## 3. 自分の担当を選ぶ

| 担当 | 実機が届く前にPCで作るもの | 実機が届いた後に確かめるもの |
|---|---|---|
| [Mainの手順](../development/MAIN_GUIDE.md) | 仮想センサーを読み、落下と着地を判定する | 実センサーの向き・単位・時刻、実測ログでの判定 |
| [Cameraの手順](../development/CAMERA_GUIDE.md) | 画像1枚の検査、左右を順に撮った組の照合・保持 | **基板1枚で左→右にカメラを切り替える**撮影、保存・再送 |
| [Drive（走行）の手順](../development/DRIVE_GUIDE.md) | 指令から左右速度を計算し、指令が切れたら停止する | モーターの左右・向き、直進・旋回・停止時間 |

画像処理担当は[左右画像の収録と測距](../../ros2_ws/src/ino_vision/README.md)、班長・地上局担当は[撮影IDと保存応答](../../ground_station/INO_DEVELOPMENT.md)から始めます。

## 4. 担当コードをGUIで試す（編集のたびに）

ホームの「担当別の入口」で① **担当コードをビルド・試験** を押します。②はMainの降下シミュレーション、③はCameraの順次撮影シミュレーションを開く入口です。

![ホームの担当別の入口。上段が全担当のPC試験、その下にMainとCameraのシミュレーション](images/role-home.png)

次の画面で① **担当** を選び、② **ビルドしてPC試験を実行** を押します。「ビルド」は編集したC++を実行できる形にすることです。③に **PC試験に合格しました。** と出れば初日の環境確認は完了です。失敗時は同じ画面のログを確認します。

![担当選択とPC試験の実行ボタン、その下の結果表示](images/role-test.png)

変更を提出するときはGitHubに変更のレビュー依頼（PR）を作り、**何を入力したか・何を期待したか・実際に何が出たか**を書きます。PC、Gazebo、実機のどこで試したかも添えます。[試験と結果の残し方](../development/TESTING_GUIDE.md)
