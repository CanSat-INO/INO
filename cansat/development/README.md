# 機体モジュールの開発用ひな形

担当者が編集する入口は `include/MainScaffold.h`、 `include/DriveScaffold.h`、 `include/CameraScaffold.h` の `update(const Inputs&, float dt)`。その担当のInput/Output型と `interfaces/include/ino/` の共通型を通じて仮想ベンチに接続する。

```bash
# リポジトリ直下。mainはdriveまたはcameraに置き換え可能
bash scripts/build-module.sh main
bash scripts/test-module.sh main
# 担当別の仮想ベンチとROS環境を起動した別端末から
bash scripts/run-module.sh main
```

`tests/{main,drive,camera}_smoke.cpp` は各担当の入出力シグネチャを検査する。自分の `update()` の試験は担当の `*_smoke.cpp` の `main()` に追加できる。 `tests/sdk.cpp` は未実装時の出力型の既定値・座標変換・安全ゲートを検査し、 `tests/resident.py` は担当実装から独立したExampleを試す。

担当別のAPI、入力の欠損の扱い、仮想ベンチの起動、他担当のMockおよび別PCの確認手順は [SDK開発ガイド](../../docs/setup/INO_SDK.md) を参照。
