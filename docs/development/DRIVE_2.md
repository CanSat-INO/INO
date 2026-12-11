# Drive 2　旋回・上限・通信途絶

[担当の目次](DRIVE_GUIDE.md) · [開発スタートガイド](../setup/TEAM_START.md)

## ゴールと準備

既存の仮値は幅0.50 m、並進0.25 m/s、旋回0.50 rad/sです。

## 編集と試験

1. VS Codeで配布版を開きます。共有C++の実装は `cansat/development/src/`、ヘッダーは `include/`、PC試験は `tests/` にあります。今回開く場所は `DriveKinematics.cpp` の `trackSpeeds` と `drive_smoke.cpp` です。
2. 計算そのものは実装済みです。`update` の試験に入力を追加し、左0.125、右0.375 m/sを確認します。上限超過は `InvalidCommand`、期限ちょうどは `StaleCommand`。指令が切れた後は前回出力を使わないことも検査します。
3. 保存してTest Labの「担当コードをビルド・試験」で自分の担当を選び、「ビルドしてPC試験を実行」を押します。実機・結合段階は対象のログも別に残します。

## 完了条件と次の作業

すべての境界ケースで期待値と一致すること。フル構成ではGazebo通し試験のDriveだけExternalにして `module-events.jsonl` を確認します。

**次へ** [モーター・エンコーダー・実機停止](DRIVE_3.md)。

[試験とログの詳細](TESTING_GUIDE.md) · [異常時の切り分け](../setup/TROUBLESHOOTING.md)
