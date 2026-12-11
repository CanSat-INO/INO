# 撮影要求と左右を照合する

[担当の目次](CAMERA_GUIDE.md) · [共通の編集・提出手順](../setup/TEAM_WORKFLOW.md)

**環境** 軽量構成のCamera PC試験で進められます。既存の[仮想画像試験](CAMERA_1.md)を通してください。

1. [CameraScaffold.cpp](../../cansat/development/src/CameraScaffold.cpp) の `CameraScaffold::update` を開きます。要求を受ける周期とペアが届く周期は別です。[CameraScaffold.h](../../cansat/development/include/CameraScaffold.h) のクラス内に保留中のIDを保持し、要求を受けた周期に記録します。
2. `camera_smoke.cpp` で `// Right slot has no matching image.` を検索します。既存の片側欠損の検査は残し、`main()` 末尾に**新しいcontroller**を使う正常例を追加します。まず `inputs.request = request;` と `inputs.pair.reset();` で呼び、次に `inputs.request.reset();` と `inputs.pair.emplace();` を実行して左右を設定します。
3. 左右の `metadata.capture_id` と `pair_id` を7、`side` を `Left`、`Right`、`size_bytes` を3にし、両方の `resource` に `std::make_shared<FixtureFrame>()` を設定します。次の `update` の `result.state` が `Held`、`result.capture_id` が7と検査します。右IDだけ8の例では、新しいcontrollerに同じ順序で与え、`Held` に進まないことを検査します。
4. 正常例が失敗することを確認してから `update` の処理を追加します。左右それぞれの `readFrame` が取得パスの検査に使えます。取得時刻は `metadata.acquired_at` にあり、左右の時間差を比較するには同じ時計の種類が必要です。

**完了条件** 正常ペアのみ対応IDで `Held`。片側欠損とID不一致で保持完了を返しません。

**次へ** [保存応答・再送の境界](CAMERA_ACK.md)。
