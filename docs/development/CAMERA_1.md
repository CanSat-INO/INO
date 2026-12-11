# Camera 1　画像1枚と順次撮影を見る

[担当の目次](CAMERA_GUIDE.md) · [開発スタートガイド](../setup/TEAM_START.md)

## ゴールと準備

ホームの「Camera：カメラ試験」→「試験条件」→「基本条件」→「停止後順次」→「自動走行・撮影を開始」。結果・点群から保存先を開きます。

## 編集と試験

1. VS Codeで配布版を開きます。共有C++の実装は `cansat/development/src/`、ヘッダーは `include/`、PC試験は `tests/` にあります。今回開く場所は `camera_smoke.cpp` の `main()` と `CameraScaffold.h` の `CameraInputs::readFrame` です。
2. 同梱の `FixtureFrame` の3バイトは読み出し検査用です。画像としてはGazeboで保存した左右画像の一方をPCで開き、寸法とファイルサイズを記録します。空配列を返すfixtureを足し、`readFrame` が空になることを検査します。
3. 保存してTest Labの「担当コードをビルド・試験」で自分の担当を選び、「ビルドしてPC試験を実行」を押します。実機・結合段階は対象のログも別に残します。

## 完了条件と次の作業

GUIのCamera PC試験が通り、実画像の寸法と `capture-motion.csv` の左右取得時刻を説明できます。読めないときは画像のパスと実行ログを確かめます。

**次へ** [撮影ID・保持・保存応答](CAMERA_2.md)。

[試験とログの詳細](TESTING_GUIDE.md) · [異常時の切り分け](../setup/TROUBLESHOOTING.md)
