# 撮影要求と左右を照合する

[担当の目次](CAMERA_GUIDE.md) · [共通の編集・提出手順](../setup/TEAM_WORKFLOW.md)

**環境** 軽量構成のCamera PC試験で進められます。既存の[仮想画像試験](CAMERA_1.md)を通してください。

1. [CameraScaffold.cpp](../../cansat/development/src/CameraScaffold.cpp) の `CameraScaffold::update` を開きます。要求を受ける周期とペアが届く周期は別です。[CameraScaffold.h](../../cansat/development/include/CameraScaffold.h) のクラス内に保留中のIDを保持し、要求を受けた周期に記録します。
2. `camera_smoke.cpp` で `// Right slot has no matching image.` を検索します。既存の片側欠損の検査は残し、`main()` 末尾に**新しいcontroller**を使う正常例を追加します。まず `inputs.request = request;` と `inputs.pair.reset();` で呼び、次に `inputs.request.reset();` と `inputs.pair.emplace();` を実行して左右を設定します。
3. 左右の `metadata.capture_id` と `pair_id` を7、`side` を `Left`、`Right`、`size_bytes` を3にし、両方の `resource` に `std::make_shared<FixtureFrame>()` を設定します。次の `update` の `result.state` が `Held`、`result.capture_id` が7、`diagnostic` が `ino::Error::None` と検査します。右IDだけ8の例では、新しいcontrollerに同じ順序で与え、`Held` に進まないことを検査します。
   正常例の最後の `update()` を次の検査にします。`normal` はこのケース用に新しく作った `CameraScaffold` の変数名です。

   ```cpp
   const auto held = normal.update(inputs, 0.05f);
   if (held.result.state != ino::EventState::Held
       || held.result.capture_id != request.capture_id
       || held.diagnostic != ino::Error::None) return 1;
   ```

4. GUIでCameraのPC試験を実行し、正常例が失敗することを確認してから `update` の処理を追加します。正常に保持できた分岐で `result.state`、`result.capture_id`、`diagnostic` の3つを設定します。C++アダプターは、その周期のペア入力があり、この3条件がそろうと `image_retained` を通知します。[アダプターの `cameraTick`](../../examples/module_adapters/resident.cpp)

   左右それぞれの `readFrame` が取得パスの検査に使えます。取得時刻は `metadata.acquired_at` にあり、左右の時間差を比較するには同じ時計の種類が必要です。

**完了条件** 再試験に合格し、正常ペアで `Held`、対応ID、`Error::None` がそろいます。片側欠損とID不一致で保持完了を返しません。

**次へ** [保存応答・再送の境界](CAMERA_ACK.md)。
