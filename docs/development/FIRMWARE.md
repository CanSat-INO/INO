# 担当ファームウェアの検証

| 検証 | 対象と確認結果 |
|---|---|
| Test LabのPC試験 | 共有Scaffoldと担当テスト。基板側 `src/main.cpp` はPlatformIOで確認します。 |
| PlatformIOビルド | 基板向けのリンクとコンパイル。USB接続前にも実行できます。 |
| 書き込みとシリアル | 合意済みの基板に入れ、起動メッセージと挙動を観測します。 |

**準備** VS CodeのPlatformIO IDE拡張、またはPlatformIO Coreを入れて `pio --version` を確認します。WindowsでUSBをWindows側から扱う場合は、同じ作業ツリーをPlatformIOから参照できることを確かめます。WSL側で書き込む場合はUSBデバイスがUbuntuで見える接続が必要です。

**ビルド** リポジトリ直下の端末で実行します。例の `drive` を `main` または `camera` に替えます。3担当の `esp32s3_example` はESP32-S3 DevKitC-1の例用構成です。実機型番・ピン・メモリーの設定はハード班と合わせます。

```bash
pio run -d cansat/drive -e esp32s3_example
```

`SUCCESS` を確認します。初回は依存ダウンロードに時間がかかります。

**書き込みと観測** 例用の設定と一致する開発基板で、駆動系を無効にした状態から始めます。データ通信対応USBを接続して `pio device list` でポートを確認します。下の `/dev/ttyACM0` は実際のポートに替えます（Windowsの例は `COM5`）。

```bash
pio run -d cansat/drive -e esp32s3_example -t upload --upload-port /dev/ttyACM0
pio device monitor -p /dev/ttyACM0 -b 115200
```

書き込みの `SUCCESS` の後にモニターを開き、必要なら基板をリセットして `Drive SDK fixture`（Main・Cameraも担当名）を確認します。終了はCtrl+C。ポートが開かなければ別のモニターを閉じ、ケーブルとポートを再確認します。起動表示まで確認したら、[Main](MAIN_3.md)・[Camera](CAMERA_3.md)・[Drive](DRIVE_3.md)の個別項目を実測します。
