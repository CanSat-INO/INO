# Main担当 — センサーから機体の状態を判断する

Mainは「落下したか」「着地したか」を判断し、DriveやCameraに要求を渡す担当です。[最初の環境準備とPC試験](../setup/TEAM_START.md)

## 開発ロードマップ

1. [仮想入力と落下判定](MAIN_1.md)
2. [着地・入力異常・再起動](MAIN_2.md)
3. [結合と実測](MAIN_3.md)（実機接続・結合）

以下は担当作業の早見表です。初めての人は上の1から進みます。

## 実機が届く前

1. **まず入力を見る。** ホームの「Main：高速数値試験」で① Controllerを「SDK（担当者用）」、②シナリオを `crane`（通常降下）にして③「試験開始」。終了後、「PNG・CSV・結果・ログ」で `timeseries.png` と `sensors.csv` を開きます。次に `no-release`（放出なし）で同じ操作をします。初期の担当コードでは両方とも判定なしです。

   ![高速数値試験でSDK、シナリオ、試験開始の順に選ぶ](../setup/images/main-run.png)

2. **落下開始を判定する。** [MainScaffold.cpp](../../cansat/development/src/MainScaffold.cpp) の `MainScaffold::update` を開きます。ひな型が毎回 `sampleSensors(inputs.sensors)` を呼び、使える3軸加速度・角速度・気圧・GNSS位置を `readings_` に入れます。たとえば `readings_.pressure_pa` が空なら、その回の気圧は使えません。この呼び出しの直後が担当処理の入口です。前回から保持する判定状態は [MainScaffold.h](../../cansat/development/include/MainScaffold.h) に置きます。
3. **試験を追加する。** [main_smoke.cpp](../../cansat/development/tests/main_smoke.cpp) の `main()` で、同じcontrollerに待機→降下の入力を順に渡します。どこで `MissionState::Descent` に入るかを検査し、GUIの担当試験で「Main」を実行します。手順1も繰り返し、通常降下の初検知時刻と放出なしの誤検知の有無をPRに載せます。
4. **着地判定に進む。** 降下中→接地の候補→静止を追います。シナリオを `soft-landing`（弱い衝撃）、`no-contact`（接地なし）、`sensor-faults`（センサー異常）に替え、`events.csv` と `result.json` で早すぎる判定・見逃しを確認します。正解時刻は採点に使います。判定の開発中は分離・展開・走行を要求しません。[数値試験の結果の読み方](../../tools/sim_trials/README.md)
5. **他担当とつなぐ。** [Gazebo通し試験](../../tools/hybrid_trials/README.md#担当cppを試す)でSDK Mainを選び、最初は相手をMock（模擬装置）にします。再起動・確認情報の欠損も試し、放出・着地・展開の確認がそろうまで走行要求が出ないことを調べます。

## 実機が届いた後

[基板側のmain.cpp](../../cansat/main/src/main.cpp) の `setup()` で実センサーを準備し、`loop()` で値・単位・取得時刻・有効性を記録します。実測ログをPCで再生し、機体を静置したときの値、取り付け方向、欠損時の判定を確認します。計測結果をもとに閾値を班で決め、機構の実状態を再確認してから他担当との結合試験に進みます。
