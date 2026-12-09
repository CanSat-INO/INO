# 最初の担当PRを出す

部品の最終確認と並行して、各担当はPCで入力を一つ与え、担当コードが返した結果を確かめます。Main・Drive・Cameraの初回はUbuntuの端末だけで進められます。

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
| Main | [MainScaffold.cpp](../../cansat/development/src/MainScaffold.cpp) の `update` と [main_smoke.cpp](../../cansat/development/tests/main_smoke.cpp) | 古い位置だけが残り、GNSSが無効な入力に対して診断を返す。放出・着地が未確認なら展開・走行要求が出ないことも同じ入力で確認する。 |
| Drive | [drive_smoke.cpp](../../cansat/development/tests/drive_smoke.cpp) から [DriveScaffold.cpp](../../cansat/development/src/DriveScaffold.cpp) の `update` を呼ぶ | 仮の車幅0.50 m、前進0.25 m/s、旋回+0.50 rad/sで左右目標が0.125、0.375 m/sになる試験を追加。期限切れで有効な駆動出力が消える既存試験も通す。 |
| Camera | [CameraScaffold.cpp](../../cansat/development/src/CameraScaffold.cpp) の `update` と [camera_smoke.cpp](../../cansat/development/tests/camera_smoke.cpp) | 要求と同じCapture IDの左右画像を保持できた場合に、そのIDで `Held` を返す。片側欠損とID不一致では保持完了を返さないことを試す。 |
| 画像処理 | [ino_vision の開発手順](../../ros2_ws/src/ino_vision/README.md) | 初回は `bash scripts/setup.sh` を実行し、同ガイドの「ビルド」へ。Gazeboから左右画像を一度収録し、同じbag・校正でBMとSGBMを再生比較する。同じ取得時刻の点数と奥行き中央値を記録する。 |
| 班長・地上局 | [地上局の入出力](../../ground_station/INO_DEVELOPMENT.md) と [Cameraとの通信表](../../interfaces/can/TEAM_GUIDE_JA.md) | Camera担当とCapture IDを一つ決め、要求・左右保持・保存・保存応答の期待ログを書く。保存に失敗した例と再送時に保持を解く条件も添える。初回は机上で書ける。 |

Main・Cameraの初期実装は `NotImplemented` です。最初の緑は既存の試験が通った印です。新しい動作は先に期待値をテストに書き、実装後にその期待値が通ることを確認します。部品型番、ピン、実測が必要な閾値はTBDのまま進めます。

## 3. シミュレーションで試す

- **Mainのセンサー判断**は `bash scripts/simulate-main.sh`。今のMainをビルドし、GNSS・IMU・気圧に異常を含む同じ仮想入力（seed 27）を毎回与えます。端末で降下・着地の判定時刻を確認できます。保存先の `timeseries.png` でセンサーと状態の推移を見比べ、`sensors.csv` の入力、`events.csv` の判断、`result.json` の評価を確認します。放出なしを試すコマンドは `bash scripts/simulate-main.sh no-release` です。
- **Drive・Cameraを他担当とつなぐ段階**では、フル構成（`bash scripts/setup.sh`）で `bash tools/module_test_lab/launch_ino.sh` を起動します。「Gazebo 通し試験」でSDK Mainを選び、試す担当だけをExternalにします。初期のSDK Mainは安全停止するため、個別に指令を与える場合は[担当別ベンチ](MODULE_BENCH.md)を使います。[担当CPPの通し試験と結果の読み方](../../tools/hybrid_trials/README.md#担当cppを試す)
- **画像処理**は収録後のbagを分離ドメインで繰り返し再生できます。[再生する端末とコマンド](../../ros2_ws/src/ino_vision/README.md#gazeboなしで再現する)

## 4. 結果を出す

担当ブランチをpushし、`main` 宛てにPRを作ります。「どう確認した？」に **開始SHA、変更コミット、入力 → 期待値 → 観測した出力、結果ファイルの場所** を記載します。他の人が見られるよう、必要なログの抜粋や図も添えてください。地上局の期待ログは「机上」、PCやGazeboの観測は「シミュレーション」、実機で未確認の項目は「実機未試験」と書きます。導入で止まったら、実行したコマンド・最初のエラー・Ubuntuの版・開始SHAを班長へ共有してください。
