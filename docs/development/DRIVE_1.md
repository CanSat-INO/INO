# Drive 1　動きを見て直進後の停止を試す

[担当の目次](DRIVE_GUIDE.md) · [開発スタートガイド](../setup/TEAM_START.md)

## ゴールと準備

フル構成ならホームの「Gazebo 通し試験」でReference Main、Mock Drive/Cameraを選び「実行」。モデルが走り、停止する結果を確認します。PC試験は軽量構成でも使えます。

## 編集と試験

1. VS Codeで配布版を開きます。共有C++の実装は `cansat/development/src/`、ヘッダーは `include/`、PC試験は `tests/` にあります。今回開く場所は `drive_smoke.cpp` の `main()` と `DriveScaffold::update` です。
2. 同じcontrollerに直進指令を渡し、次に `inputs.command.reset()` して再び `update` を呼びます。既存の期限切れの前には指令をセットし直します。
3. 保存してTest Labの「担当コードをビルド・試験」で自分の担当を選び、「ビルドしてPC試験を実行」を押します。実機・結合段階は対象のログも別に残します。

## 完了条件と次の作業

直進0.25 m/sで両側0.25、欠損後は有効な `target_mps` と `simulated_twist` が残らないこと。GUIのDriveで失敗したらログの失敗条件を最初に見ます。

**次へ** [旋回・上限・通信途絶](DRIVE_2.md)。

[試験とログの詳細](TESTING_GUIDE.md) · [異常時の切り分け](../setup/TROUBLESHOOTING.md)
