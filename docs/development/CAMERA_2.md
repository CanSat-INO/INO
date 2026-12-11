# Camera 2　撮影ID・保持・保存応答

[担当の目次](CAMERA_GUIDE.md) · [開発スタートガイド](../setup/TEAM_START.md)

## ゴールと準備

同じcontrollerの1回目に `request.capture_id = 7`、次の呼び出しに左右を渡します。正常、右欠損、IDが8、左右逆を別ケースにします。

## 編集と試験

1. VS Codeで配布版を開きます。共有C++の実装は `cansat/development/src/`、ヘッダーは `include/`、PC試験は `tests/` にあります。今回開く場所は `CameraScaffold::update` と `camera_smoke.cpp` です。
2. 保留中のIDをクラスに記録し、一致した左右で `Held` を返す処理を作ります。地上局担当と、同じIDの保存応答、応答欠落、重複、違うIDを試験表にし、欠落時は保持した画像を再送できるようにします。
3. 保存してTest Labの「担当コードをビルド・試験」で自分の担当を選び、「ビルドしてPC試験を実行」を押します。実機・結合段階は対象のログも別に残します。

## 完了条件と次の作業

正しい左右だけ保持でき、応答欠落で消えず、同じIDで一度だけ解放できます。担当ベンチの模擬受信は `module-events.jsonl` で見ます。実際の保存応答の接続は地上局と確認します。

**次へ** [基板1枚で左右を切り替える](CAMERA_3.md)。

[試験とログの詳細](TESTING_GUIDE.md) · [異常時の切り分け](../setup/TROUBLESHOOTING.md)
