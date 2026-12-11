# 画像データの読み出しを検査する

[担当の目次](CAMERA_GUIDE.md) · [共通の編集・提出手順](../setup/TEAM_WORKFLOW.md)

**環境** 軽量構成で実行できます。デコード確認には同梱の [camera-sample.png](../setup/images/camera-sample.png) を使えます。画像を新たに生成する場合は「Camera：カメラ試験」→「試験条件」→「基本条件」→「停止後順次」→「自動走行・撮影を開始」を使います。[画面写真](../setup/images/camera-switch.png)

1. [camera_smoke.cpp](../../cansat/development/tests/camera_smoke.cpp) の `class FixtureFrame` を開きます。3バイトの既存値は読み出し用の模擬データです。デコード確認用の同梱PNGは、画像の読み出し確認のために生成した図形です。実カメラの撮影画像は実機段階で別途確認します。
2. 同クラスの `public:` の直後に `explicit FixtureFrame(bool empty = false) : empty_(empty) {}` を追加します。`readEncoded()` の先頭に `if (empty_) return std::vector<std::uint8_t>{};` を追加し、クラス末尾の `};` の手前に `private:` と `bool empty_;` を追加します。既定のコンストラクター呼び出しでも従来どおり3バイトが返ります。
3. `main()` 末尾の `return 0;` の直前に以下を追加します。

```cpp
    frame.metadata.size_bytes = 0;
    frame.resource = std::make_shared<FixtureFrame>(true);
    if (inputs.readFrame(ino::ImageSide::Left)) {
        std::cerr << "Empty frame was accepted\n";
        return 1;
    }
```

4. 保存し、Test Labホームの「担当コードをビルド・試験」→「Camera」→「ビルドしてPC試験を実行」を押します。失敗した場合はログの担当テスト名と最初のエラーを確認します。

**PNGの確認** 同じ作業フォルダーの `docs/setup/images/camera-sample.png` をファイルマネージャーから画像ビューアーで開き、色の異なる4区画が表示されることを確認します。画像のプロパティで幅64 × 高さ48 px、ファイルサイズをバイト単位で記録します。端末ではリポジトリ直下で以下を実行できます。

```bash
file docs/setup/images/camera-sample.png
wc -c < docs/setup/images/camera-sample.png
```

**完了条件** 正常3バイトは読め、右欠損・長さ不一致・空フレームを拒否します。表示用画像では解像度とファイルサイズを記録します。

**次へ** [撮影要求と左右の照合](CAMERA_2.md)。
