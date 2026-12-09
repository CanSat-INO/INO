# INØ SDK 担当者の開発開始

初めて参加する人は[班員の開発手順とリポジトリの見取り図](../setup/TEAM_START.md)から始めます。

Main・Drive・Cameraは他担当の完成前にPC上で開発できる。標準環境はUbuntu 26.04 / ROS 2 Lyrical / Gazebo Jetty / Zenoh。WindowsはWSL2、MacはUbuntu VMを使う。初回導入は[セットアップ](../setup/README.md)、Macは[Mac案内](../setup/MAC_SETUP.md)。信頼できるC++だけを実行する。

[配布SHAから作った担当ブランチ](../setup/TEAM_QUICKSTART.md#利用する版を選ぶ)で作業します。既存の担当コードがある場合は別の作業ツリーを用意し、元の差分と実験データを残してください。リポジトリ直下で `git status --short --branch` と `git rev-parse HEAD` を記録します。

1. 下の表から自分のCPPを開き、ガイドの該当段階に沿って担当テストと処理を更新します。保持状態や宣言が必要なときだけ担当ヘッダーを変更します。
2. ホームの「担当コードをビルド・試験」で担当を選び「ビルドしてPC試験を実行」を押します。端末からは `bash scripts/test-module.sh main`（Drive・Cameraでは引数を変更）も使えます。このコマンドはビルドとCTestを行います。ビルドだけが必要なら `bash scripts/build-module.sh main` を使います。
3. 担当別ベンチで `run-module.sh` を使う場合は、再ビルド済みの実行ファイルを起動します。**run-module.shは再ビルドしません。** 編集後は一度停止し、手順2に戻り、別の実行結果として再試験します。
4. 期待結果と実際のログ、使用SHA、未確定事項をまとめ、担当ブランチからPRを作ります。mainへ直接pushしません。

| 担当 | 実装を編集 | 宣言・担当状態 | ガイド |
|---|---|---|---|
| Main | `cansat/development/src/MainScaffold.cpp` | `include/MainScaffold.h` | [Main](MAIN_GUIDE.md) |
| Drive | `cansat/development/src/DriveScaffold.cpp` | `include/DriveScaffold.h` | [Drive](DRIVE_GUIDE.md) |
| Camera | `cansat/development/src/CameraScaffold.cpp` | `include/CameraScaffold.h` | [Camera](CAMERA_GUIDE.md) |

`.h` はクラス・入力と出力の宣言や、tick間で残すメンバー変数を置く。`.cpp` は処理を書く。`update(inputs, dt)` は繰り返し呼ばれ、同じインスタンス内のメンバーは次の呼出しにも残る。`dt` は秒で、正・有限を確認してから使う。比較する時刻のClockDomainを一致させる。共有の `interfaces/include/ino/` やCAN/TWELITE/Wi-Fi仕様は担当だけで変更しない。必要な変更は関係者と相談する。

SDKではMain・Cameraの初期実装は `NotImplemented` を返し、Driveは有効な指令から仮想の左右目標速度を返す。Exampleは接続確認用、Reference Missionは仮定に基づく参考処理、Test Doubleは評価器の検証用である。Mockは他担当の代替、Externalは外部の担当プログラムを接続する設定。試験が最後まで実行できても、判定の正確さや実機性能に合格したことにはならない。Ground Truthは評価用でMainの入力として使わない。標準の「Gazebo 通し試験」は **Reference Main＋Mock Drive/Camera** を使用します。担当CPPはここへ自動的に差し替わらないため、SDK数値試験や担当別ベンチを使い、通し試験では[SDK Main・Externalを明示選択](../../tools/hybrid_trials/README.md#担当cppを試す)します。

共通型・数値アルゴリズムはPCでも使えるC++に置く。ESP32やRP2350のGPIO・通信・時計・センサーはIO層に分け、ホストの共通コードへ実機専用ライブラリを直接持ち込まない。配線、単位、時刻、機器仕様は実機担当と確認し、未確定値を決め打ちしない。

[試験と教材](TESTING_GUIDE.md) / [SDK詳細](../setup/INO_SDK.md) / [担当別ベンチ](../setup/MODULE_BENCH.md)
