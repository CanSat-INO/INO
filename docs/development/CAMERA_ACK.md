# 保存応答と再送を設計する

[担当の目次](CAMERA_GUIDE.md) · [共通の編集・提出手順](../setup/TEAM_WORKFLOW.md)

**環境** PC上で状態表と模擬入力の試験を進められます。Gazeboは模擬イベントを追うときに使います。

| 経路 | 現在確認できること |
|---|---|
| 担当別ベンチ | `module_bench.py` の `transfer` はMock地上局で左右のファイルが存在すると `image_received` を送ります。 |
| C++アダプター | `resident.cpp` の `cameraTick` が受け、`inputs.status.valid`、`status.station_received`、`status.latest.capture_id` として渡します。 |
| 実地上局 | 保存完了をCameraへ返す経路は設計・合意が必要です。共通型の `acknowledgeSaved(capture_id)` はインターフェース宣言です。CAN草案の `0x320 ImageTransferStatus` はCamera発の状態通知です。 |

[ベンチ](../../ros2_ws/src/ino_mission_sim/tools/module_bench.py) · [アダプター](../../examples/module_adapters/resident.cpp) · [CAN草案](../../interfaces/can/TEAM_GUIDE_JA.md) · [地上局](../../ground_station/INO_DEVELOPMENT.md)

1. `camera_smoke.cpp` の正常保持ケースに続けて、同じcontrollerに `inputs.request.reset(); inputs.pair.reset();` の状態でステータスを渡します。無効ステータス、受信フラグなし、異なるID、同じIDの順にケースを用意します。模擬受信の条件は `status.valid && status.station_received && status.latest.capture_id == 保持中のID` です。
2. `CameraScaffold::update` と担当ヘッダーで、保持枠の満杯、要求タイムアウト、通信断でも同じ画像を維持する条件を決めます。状態検査では「欠落・別IDで保持継続」「一致IDの模擬応答で一度だけ解放」を確認します。期限・再試行回数は試験値として記録します。
3. 実送信をつなぐ前に地上局担当と、Wi-Fiの転送形式、保存完了とみなす条件、ACKの戻り経路・撮影ID照合・重複処理を決めます。BenchのACKを受ける試験と、実際に保存した左右を再読込してから応答する試験を個別に記録します。

**着手順** いまのAPIで模擬入力の保持・解放まで試験できます。地上局との保存応答の接続は、応答経路と完了条件を合意してから進めます。

**完了条件** 模擬応答で保持と解放を検証でき、実装前の通信合意項目が記録されています。

**次へ** [実カメラの切替試験](CAMERA_3.md)。
