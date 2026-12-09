# 班員の開発手順

部品の最終確認と並行して、PCで担当開発を始めます。SDKはセンサー値や指令を担当コードに渡し、返り値を記録します。今回の出発点ではMainの落下・着地検知とCameraの実撮影は未実装です。Driveには受理済み指令を仮の左右目標速度に変換する処理があります。実機のモーター出力はこれから接続します。[担当の要求と最初の作業](../requirements.md)

## このリポジトリの読み方

たとえば「写真を1組撮る」とき、Mainが撮影ID付きの要求を出し、CameraがそのIDの左右画像を保持します。地上局が保存を確認したら、Cameraが対応する画像を解放します。走行時にはMainからDriveへ指令が渡り、Driveが左右の目標速度を計算します。担当別に、この流れの一部分をPCで作ってからつなぎます。

| やりたいこと | 開く場所 | そこで扱うもの |
|---|---|---|
| 機体の判断を変える | [共有C++](../../cansat/development/README.md) | `src/○○Scaffold.cpp` の `update` が入力1回分を受けて結果を返します。`include/` に入出力と保持状態、`tests/` に同じ関数を呼ぶPC試験があります。 |
| 基板と部品をつなぐ | [Main](../../cansat/main/src/main.cpp)・[Drive](../../cansat/drive/src/main.cpp)・[Camera](../../cansat/camera/src/main.cpp) の基板用プログラム | `setup()` が起動時の処理、`loop()` が繰り返す処理です。実センサー・モーター・カメラの入出力を接続する場所です。 |
| 担当間で渡すデータを調べる | [共通のC++型](../../interfaces/include/ino/types.hpp)・[通信仕様](../../interfaces/README.md) | 指令・撮影ID・状態・単位の定義です。通信仕様を変えるときは相手担当と班長で版・互換性を確認します。 |
| 相手の完成前に試す | [数値試験](../../tools/sim_trials/README.md)・[担当別ベンチ](MODULE_BENCH.md)・[Gazebo通し試験](../../tools/hybrid_trials/README.md) | 数値試験はセンサー時系列でMainを反復評価します。ベンチでは自分の担当をExternal、相手をMock（模擬装置）にできます。通し試験で自分のMainを使うときはSDK Mainを選びます。 |
| 撮影後の処理を追う | [画像処理](../../ros2_ws/src/ino_vision/README.md)・[地上局](../../ground_station/INO_DEVELOPMENT.md) | 画像処理担当はROS 2で左右画像を解析します。地上局担当は受信・保存・監視を扱います。 |

**初めての人**は下の手順1で担当ブランチを作ってください。**環境がある人**は自分のガイドから再開できます。

- [Mainの開発手順](../development/MAIN_GUIDE.md) — 通常降下と放出なしの比較、落下検知、着地検知、再起動と他担当への要求
- [Driveの開発手順](../development/DRIVE_GUIDE.md) — 指令欠損時の停止、期限と上限、基板での停止・直進、旋回と実測
- [Cameraの開発手順](../development/CAMERA_GUIDE.md) — 単眼画像のPC試験、実機撮影、左右照合、地上局の保存応答と解放

## 1. 自分の作業場所を作る

Windowsは[WSL2にUbuntu 26.04を入れる手順](README.md)、Macは[Ubuntu仮想マシンの手順](MAC_SETUP.md)を使います。Ubuntuを開き、下の `drive` を自分の担当（`main`、`drive`、`camera`、`vision`、`station`）にして実行します。既に作業中の人は新しいフォルダー名を選んでください。

```bash
role=drive
git clone -b main https://github.com/CanSat-INO/INO.git ~/INO-team-dev
cd ~/INO-team-dev
git switch -c "feature/$role-first"
git rev-parse HEAD
```

最後に出たSHAをPR用に控えます。全員で同じ試験を再現するときは、班長が共有したSHAを `git switch -c "feature/$role-first"` の末尾に付けて開始します。

## 2. 自分の担当を一つ選ぶ

**Main・Drive・Camera** はここで `bash scripts/setup.sh --light-dev` を初回だけ実行します。セットアップの最後に環境診断が走ります。続けて `bash scripts/test-module.sh "$role"` を実行し、末尾の `100% tests passed` を確認してください。以降は編集するたびにこのテストコマンドを繰り返せば、担当コードが再ビルドされます。

| 担当 | 最初に触る場所 | 1本目のPRで確認すること |
|---|---|---|
| Main | [MainScaffold.cpp](../../cansat/development/src/MainScaffold.cpp) の `update` と [数値試験](../../tools/sim_trials/README.md) | 通常降下と放出なしのIMU・気圧の時系列を見比べ、利用できる入力で落下開始を検知する最初の処理を書く。PRに判定条件、通常降下での判定時刻、放出なしでの誤判定の有無を載せる。 |
| Drive | [drive_smoke.cpp](../../cansat/development/tests/drive_smoke.cpp) と [DriveScaffold.cpp](../../cansat/development/src/DriveScaffold.cpp) | 同じコントローラーに指令なし→有効な直進→指令欠損を順に与える試験を作る。仮の左右目標速度とPWM出力の有無を記録し、最後に直進目標が残らないことを確認する。既存の期限切れ試験も使える。 |
| Camera | [Cameraの基板側入口](../../cansat/camera/src/main.cpp) と [Cameraの担当領域](../../cansat/camera/) | 単眼の試験を準備する。PCでテスト画像1枚を開いて寸法とデータ量を記録し、空データなら取得失敗とする。PRに使用した入力と結果を載せる。部品確定後、選定した基板・カメラで初期化→1枚撮影→保存した画像を開くところまで確認する。 |
| 画像処理 | [ino_vision の開発手順](../../ros2_ws/src/ino_vision/README.md) | 初回は `bash scripts/setup.sh` を実行し、同ガイドの「ビルド」へ。Gazeboから左右画像を一度収録し、同じbag・校正でBMとSGBMを再生比較する。同じ取得時刻の点数と奥行き中央値を記録する。 |
| 班長・地上局 | [地上局の入出力](../../ground_station/INO_DEVELOPMENT.md) と [Cameraとの通信表](../../interfaces/can/TEAM_GUIDE_JA.md) | Camera担当とCapture IDを一つ決め、要求・左右保持・保存・保存応答の期待ログを書く。保存に失敗した例と再送時に保持を解く条件も添える。初回は机上で書ける。 |

**次の段階**　Mainは落下検知の後、降下中・接地の衝撃・接地後の静止を入力にして着地検知を作ります。シミュレーターの正解時刻は評価だけに使います。両判定を開発している間は分離・展開・走行の要求を出しません。Driveはハード班と接続を確認して実機の停止と直進を試し、その後に旋回を扱います。Cameraは実際の単眼画像を確認してから、左右撮影、撮影IDの照合、保持・転送に進みます。部品型番、ピン、実測が必要な閾値はTBDです。

## 3. シミュレーションで試す

- **Mainの初回**は `bash scripts/simulate-main.sh crane`（通常降下）、次に `bash scripts/simulate-main.sh no-release`（放出なし）を実行します。どちらもseed 27で、初期の担当コードは両方とも「判定なし」です。保存先の `timeseries.png` と `sensors.csv` で入力を見比べ、実装後に同じコマンドを再実行し、`events.csv` と `result.json` で判定の変化を確認します。センサー異常を試す段階では引数なしで実行します。
- **Drive・Cameraを他担当とつなぐ段階**では、フル構成（`bash scripts/setup.sh`）で `bash tools/module_test_lab/launch_ino.sh` を起動します。「Gazebo 通し試験」でSDK Mainを選び、試す担当だけをExternalにします。初期のSDK Mainは安全停止するため、個別に指令を与える場合は[担当別ベンチ](MODULE_BENCH.md)を使います。[担当CPPの通し試験と結果の読み方](../../tools/hybrid_trials/README.md#担当cppを試す)
- **画像処理**は収録後のbagを分離ドメインで繰り返し再生できます。[再生する端末とコマンド](../../ros2_ws/src/ino_vision/README.md#gazeboなしで再現する)

配布版で `simulate-main.sh` が見つからない場合は、既存CLIで同じ2ケースを実行できます。

```bash
out=$(mktemp -d)
for scenario in crane no-release; do
  /usr/bin/python3 tools/sim_trials/run.py --controller sdk --scenario "$scenario" --seed 27 --plot --out "$out/$scenario" || break
done
echo "$out"
```

## 4. 結果を出す

担当ブランチをpushし、`main` 宛てにPRを作ります。「どう確認した？」に **開始SHA、変更コミット、入力 → 期待値 → 観測した出力、結果ファイルの場所** を記載します。他の人が見られるよう、必要なログの抜粋や図も添えてください。地上局の期待ログは「机上」、PCやGazeboの観測は「シミュレーション」、実機で未確認の項目は「実機未試験」と書きます。導入で止まったら、実行したコマンド・最初のエラー・Ubuntuの版・開始SHAを班長へ共有してください。
