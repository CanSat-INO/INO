# Drive担当の開発手順

Drive（走行担当）は、Mainから届いた指令を左右の目標速度に変換し、指令が途絶えたときは自分で停止します。今の実装には左右速度の計算と期限検査があります。まずPCで「指令が消えた次の周期」を試します。[ブランチと環境の準備](../setup/TEAM_START.md)

## 1. 停止 → 直進 → 指令欠損を1本の試験にする（最初のPR）

1. [drive_smoke.cpp](../../cansat/development/tests/drive_smoke.cpp) の `main()` を開きます。既存の `idle` は指令なし、`forward` は有効な直進、`expired` は指令が残ったまま期限に達したケースです。
2. 同じ `DriveScaffold controller` に直進を渡した後、`inputs.command.reset()` で指令を消してもう一度 `update` を呼ぶケースを追加します。既存の期限境界ケースにも指令が入るようにします。仮の直進0.25 m/sでは左右とも0.25 m/s、欠損後は `target_mps` と `simulated_twist` に有効な駆動が残らず、全区間で `motor_pwm` が空であることを検査します。
3. リポジトリ直下で `bash scripts/test-module.sh drive` を実行します。期待と異なった周期は [DriveScaffold.cpp](../../cansat/development/src/DriveScaffold.cpp) の `DriveScaffold::update` で追います。最初の欠損検査から、指令の形式・鮮度、設定、速度制限、左右目標の順に処理されます。期待どおりなら試験追加だけでこの段階は完了です。

## 2. 上限と停止理由を試す

同じテストの有効指令から一項目ずつ変え、`DriveOutputs.diagnostic` も検査します。例として、速度上限を超えたら `InvalidCommand`、指令の有効期限ちょうどでは `StaleCommand`、幅が未設定なら `InvalidConfiguration` が現在の期待値です。各ケースで左右に駆動目標が出ないことを確かめます。

[DriveScaffold.h](../../cansat/development/include/DriveScaffold.h) に入力・出力とcontrollerの宣言があります。実際の受信経路は別にセッション・展開許可・順序を検査します。担当関数へ直接指令を渡す単体試験の後、[担当別ベンチ](../setup/MODULE_BENCH.md)でDriveをExternalにし、送信を止めたときの要求・応答・停止を `module-events.jsonl` で追います。

## 3. 基板で停止と直進を確認する

[基板側のmain.cpp](../../cansat/drive/src/main.cpp) の `setup()` は固定入力で共有コードを呼び、`loop()` は待機します。`pio run -d cansat/drive` で基板向けのビルドを確認できます。実機を接続する前に、ハード班とドライバー型番、ピン、左右の向き、停止時の出力、展開完了の確認方法を合わせます。

実装時は受信・時計・出力を基板側に置き、同じcontrollerへ各周期の入力を渡します。毎周期、返った要求を反映し、空出力や期限切れで前周期のPWMが残らないようにします。最初は無駆動で出力状態を観測します。実機の走行許可条件がそろった試験では、停止→直進→指令途絶の順に、左右の向き・停止までの時間・再起動後に新しい指令を待つことを記録します。

## 4. 旋回と実測へ広げる

[DriveKinematics.cpp](../../cansat/development/src/DriveKinematics.cpp) の `ino::drive::trackSpeeds` が左右速度を計算します。[計算単体試験](../../cansat/development/tests/drive_kinematics.cpp) の例は、仮の幅0.50 m、並進0.25 m/s、左旋回0.50 rad/sで、左0.125 m/s・右0.375 m/sです。同じ入力を `drive_smoke.cpp` で `update` に通し、設定や検査を含めても左・右がこの順に返るか確認します。

実機では直進確認後に旋回を試し、目標と左右の実測を並べます。エンコーダーを使う段階では `DriveInputs.encoder` の有効性、左右、回転の向きと単位を先に確認します。仮想履帯の速度と実カウントは別々に記録し、閉ループ制御の要否を決めます。[担当要求](../requirements.md)

[リポジトリの見取り図](README.md) · [再ビルド・ベンチ接続](../setup/INO_SDK.md)
