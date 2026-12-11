# Drive担当 — 直進・旋回・停止を扱う

Drive（走行担当）は、Mainの指令を左右の目標速度に変換し、指令が切れたら自分で停止します。[最初の環境準備とPC試験](../setup/TEAM_START.md)

## 開発ロードマップ

1. [動きを見て直進後の停止を試す](DRIVE_1.md)
2. [旋回・上限・通信途絶](DRIVE_2.md)
3. [モーター・エンコーダー・実機停止](DRIVE_3.md)（実機接続・結合）

以下は担当作業の早見表です。初めての人は上の1から進みます。

## 実機が届く前

1. **直進してから指令を切る。** [drive_smoke.cpp](../../cansat/development/tests/drive_smoke.cpp) の `main()` を開きます。`idle` は指令なし、`forward` は直進、`expired` は指令が期限に達した例です。同じcontrollerで、直進の次に `inputs.command.reset()` してもう一度 `update` を呼ぶ試験を加えます。既存の期限切れ試験にも指令が入るようにします。
2. **GUIで結果を見る。** ホームの「担当コードをビルド・試験」→「Drive」→「ビルドしてPC試験を実行」。直進0.25 m/sで左右とも0.25 m/s、欠損後は駆動目標が残らず、モーターへの出力 `motor_pwm` が空であることを試験で確かめます。[押す場所の画像](../setup/TEAM_START.md#4-担当コードをguiで試す編集のたびに)
3. **異常な指令を試す。** [DriveScaffold.cpp](../../cansat/development/src/DriveScaffold.cpp) の `DriveScaffold::update` が処理の入口です。期限ちょうどでは `StaleCommand`、速度上限超過では `InvalidCommand` になることを、同じテストに1ケースずつ加えます。ベンチから渡る仮想エンコーダーは [DriveInputs.encoder](../../cansat/development/include/DriveScaffold.h) で確認できます。
4. **旋回を試す。** [DriveKinematics.cpp](../../cansat/development/src/DriveKinematics.cpp) の `trackSpeeds` に仮の幅0.50 m・並進0.25 m/s・左旋回0.50 rad/sを与えた例では、左0.125、右0.375 m/sです。[既存の計算試験](../../cansat/development/tests/drive_kinematics.cpp)を参考に、同じ指令を `update` に通した結果も調べます。

## 実機が届いた後

1. ハード班とモータードライバーの型番、ピン、停止出力、展開完了の確認方法を合わせます。[基板側のmain.cpp](../../cansat/drive/src/main.cpp) の `setup()` に初期化、`loop()` に指令の受信と周期ごとの出力反映をつなぎます。
2. まずモーターを駆動せず、指令欠損・期限切れ・再起動で直前の出力が残らないことを観測します。実機試験の許可条件がそろったら停止→直進→旋回を試します。左右の向き、目標と実測の速度、指令途絶から停止までの時間を記録します。
