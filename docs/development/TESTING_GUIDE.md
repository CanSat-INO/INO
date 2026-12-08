# 試験の進め方

担当の `tests/main_smoke.cpp`、`drive_smoke.cpp`、`camera_smoke.cpp` に、自分の実装に合った入力と期待値を追加する。初期smokeは署名と分離した.cppの呼出しを確認する。`tests/sdk.cpp` は共通型・安全ゲートを検査し、`tests/resident.py` は接続Exampleを検査する。担当が実装した後のupdateに `NotImplemented` を要求しない。`test-module.sh` はビルドとテストを行う。`build-module.sh` はビルドのみ、`run-module.sh` は既存バイナリの起動のみ。CPP変更時はビルドしてから起動し直す。

```bash
bash scripts/test-module.sh main  # drive / camera も同様
cmake -S cansat/development -B /tmp/ino-sdk-build
cmake --build /tmp/ino-sdk-build --target ino_training_examples
ctest --test-dir /tmp/ino-sdk-build -R ino_training_examples --output-on-failure
```

`tests/training_examples.cpp` は教材専用。Mainの正常・無効・期限切れ、Driveの仮の左右速度・制限・指令途絶、CameraのID照合・左右欠損・重複を学ぶための例で、実機仕様でも本番実装でもない。仮の幅・速度・鮮度値を実機の推奨値にしない。自分の試験では、正常値だけでなく欠損、異常、停止、境界値を確認し、失敗を検知できる期待値を置く。

Mainの高速数値試験は[手順](../../tools/sim_trials/README.md)の `--controller sdk` を使う。変更後は再ビルドする。保存済みworkerは自動更新されず、作り直しが必要。独自ヘッダーはヘッダー単独でコンパイルできる形式を維持する。独自の複数.cpp指定は現在の数値CLIには未対応。SDK標準の.cppは自動リンクされる。

`result.json` は状態・条件・版と判定、`sensors.csv` は取得値とSDKに渡した値、`events.csv` は状態遷移・要求、`ground_truth.csv/json` は評価用、`controller.stderr.log` はデバッグ情報。欠損や鮮度切れの列と最新取得値を区別する。未合意の許容遅延は正式合否ではない。Drive・Cameraは担当別ベンチの結果フォルダー `module-events.jsonl`・画像・起動ログを確認する。保存先は起動画面または端末に表示される。

`undefined reference` は該当.cppのリンク漏れ、古いworkerは再ビルド忘れを確認する。ROSが見つからない場合は `source scripts/sim-environment.sh`、同じ `ROS_DOMAIN_ID` と `ino_sim_wait` を確認する。Qt/Gazebo未導入時もC++と高速数値試験は実行できる。ネットワークや時刻異常は[トラブルシューティング](../setup/TROUBLESHOOTING.md)を参照。
