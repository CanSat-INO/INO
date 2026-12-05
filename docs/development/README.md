# INØ SDK 担当者の開発開始

Main・Drive・Cameraは他担当の完成前にPC上で開発できる。標準環境はUbuntu 26.04 / ROS 2 Lyrical / Gazebo Jetty / Zenoh。WindowsはWSL2、MacはUbuntu VMを使う。初回導入は[セットアップ](../setup/README.md)、Macは[Mac案内](../setup/MAC_SETUP.md)。信頼できるC++だけを実行する。

```bash
cd ~/INO                     # clone先に合わせる
# 新SDKを含む版を選んでから開始する
git status
git rev-parse HEAD
git switch -c feature/my-module
bash scripts/test-module.sh main  # drive または camera に変更可
bash tools/module_test_lab/launch_ino.sh
```

PR未マージ時の取得方法、旧配布版との違い、マージ後に配布SHAを固定する方法は[版の選択](../setup/TEAM_QUICKSTART.md#利用する版を選ぶ)を参照する。既存の変更がある場合は `git status` で確認してからブランチを切る。編集後は `git add cansat/development/src/MainScaffold.cpp` のように必要なファイルを指定し、`git commit -m "Implement ..."`、`git push -u origin feature/my-module`。GitHubでmain向けPRを作り試験結果と未確定事項を書く。mainに直接pushしない。

| 担当 | 実装を編集 | 宣言・担当状態 | ガイド |
|---|---|---|---|
| Main | `cansat/development/src/MainScaffold.cpp` | `include/MainScaffold.h` | [Main](MAIN_GUIDE.md) |
| Drive | `cansat/development/src/DriveScaffold.cpp` | `include/DriveScaffold.h` | [Drive](DRIVE_GUIDE.md) |
| Camera | `cansat/development/src/CameraScaffold.cpp` | `include/CameraScaffold.h` | [Camera](CAMERA_GUIDE.md) |

`.h` はクラス・入力と出力の宣言や、tick間で残すメンバー変数を置く。`.cpp` は処理を書く。`update(inputs, dt)` は繰り返し呼ばれ、同じインスタンス内のメンバーは次の呼出しにも残る。`dt` は秒で、正・有限を確認してから使う。比較する時刻のClockDomainを一致させる。共有の `interfaces/include/ino/` やCAN/TWELITE/Wi-Fi仕様は担当だけで変更しない。必要な変更は関係者と相談する。

SDKは各担当が実装する本番ひな形で、初期出力は `NotImplemented`。Exampleは接続確認用、Reference Missionは仮定に基づく参考処理、Test Doubleは評価器の検証用である。Mockは他担当の代替、Externalは外部の担当プログラムを接続する設定。試験が最後まで実行できても、判定の正確さや実機性能に合格したことにはならない。Ground Truthは評価用でMainの入力として使わない。B1通し試験の任意External接続は未対応。担当別ベンチとは別物。

共通型・数値アルゴリズムはPCでも使えるC++に置く。ESP32やRP2350のGPIO・通信・時計・センサーはIO層に分け、ホストの共通コードへ実機専用ライブラリを直接持ち込まない。配線、単位、時刻、機器仕様は実機担当と確認し、未確定値を決め打ちしない。

[試験と教材](TESTING_GUIDE.md) / [SDK詳細](../setup/INO_SDK.md) / [担当別ベンチ](../setup/MODULE_BENCH.md)
