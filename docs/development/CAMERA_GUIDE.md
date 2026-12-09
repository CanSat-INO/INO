# Camera担当の開発手順

最初の目標は、カメラ1台で得た画像を1枚開けることです。その後に「どの撮影要求の左右画像か」「いつ画像を解放してよいか」を実装します。左右画像から距離や地図を求める部分は画像処理担当へ引き渡します。[ブランチと環境の準備](../setup/TEAM_START.md)

## 1. PCで画像1枚の取得結果を検査する（最初のPR）

1. 開けるテスト画像を1枚用意し、ファイル形式・縦横の画素数・符号化済みデータのバイト数を控えます。空ファイルも用意します。これは撮影結果を検査するための仮入力です。
2. [camera_smoke.cpp](../../cansat/development/tests/camera_smoke.cpp) の `main()` に、単眼の取得結果を調べるケースを追加します。[画像の共通型](../../interfaces/include/ino/types.hpp)では `ImageHandle.resource->readEncoded()` でバイト列を読み、`metadata.width`・`height`・`size_bytes` で記録を参照します。resourceなし、読込失敗、0バイトを順に区別します。用意した画像を実際に開き、既知の寸法・長さと照合します。`readEncoded()` 自体は寸法を解析しません。[PCで画像ファイルを読む実装例](../../examples/module_adapters/resident.cpp)
3. リポジトリ直下で `bash scripts/test-module.sh camera` を実行します。PRには正常画像の寸法・バイト数と、空データを失敗として検出した結果を添えます。既存の「左右がそろわないときに取得完了を返さない」試験も通します。

## 2. 単眼を実機で1枚撮る

部品が決まったら、[基板側のmain.cpp](../../cansat/camera/src/main.cpp) を開きます。現在の `setup()` は空の入力を共有コードへ1回渡し、`loop()` は待機します。基板側に選定したカメラの初期化と1枚取得を追加し、返ったバッファの長さ・形式・取得時刻を記録します。ドライバー依存の宣言や依存設定は [Cameraプロジェクト](../../cansat/camera/) に置きます。型番・ピン・設定値はハード班と確認します。

`pio run -d cansat/camera` でビルドし、実機では保存した画像をPCで開いて寸法と内容を確認します。初期化失敗や空フレームも記録します。画像処理担当には実画像と使用したカメラ設定を渡します。

## 3. 撮影要求と左右の画像を照合する

[CameraScaffold.cpp](../../cansat/development/src/CameraScaffold.cpp) の `CameraScaffold::update` が担当の入口です。[CameraScaffold.h](../../cansat/development/include/CameraScaffold.h) の `CameraInputs.request` に要求、`pair` に左右2枠が入ります。追跡中のIDや保持中のハンドルは `CameraScaffold` のメンバーに置けます。`associateStereoPair` などの補助関数は現状ひな形です。

`camera_smoke.cpp` の既存の片側欠損例を起点に、同じ要求IDで正常ペア・右欠損・別の要求ID・左右が両方Leftのケースを順に作ります。左右の役割、要求との `capture_id` 一致、左右の `pair_id` 一致、読み出せる画像を検査してから保持します。正常ペアだけが対応するIDで `Held` に進み、欠損時には再撮影できることを確認します。同期を評価するときは左右の `acquired_at` と時計の種類を記録し、許容差は画像処理担当と決めます。

## 4. 転送と保存応答を地上局につなぐ

地上局担当と同じ撮影IDを1件選び、「要求→左右保持→転送→地上局保存→保存応答→解放」の期待ログを作ります。`update` の保持状態と、基板側の画像バッファの寿命を揃えます。再撮影が必要な片側欠損と、保持中の同じ左右画像を再送できる通信失敗を別ケースにします。[通信表](../../interfaces/can/TEAM_GUIDE_JA.md) · [地上局の担当範囲](../../ground_station/INO_DEVELOPMENT.md)

- **PC試験**　同じcontrollerに正常応答、応答欠落、異なるIDの応答、重複要求を与え、各段階のID・状態・空き枠を記録します。保存の確認前は対応画像を保持し、重複で二重解放しないことを確かめます。
- **結合試験**　[Camera独立試験](../setup/INO_SDK.md#cameraの独立試験)のExternal Cameraで `module-events.jsonl` と左右画像を追います。`CameraStatus.station_received` は仮想受信の表示です。実機では地上局で保存した左右を再度開けることと、そのIDの保存応答で保持を解いたことを両担当のログで確かめます。Wi-Fi再接続と保持枠が満杯の場合もここで試します。

[リポジトリの見取り図](README.md) · [再ビルドと試験結果の読み方](TESTING_GUIDE.md)
