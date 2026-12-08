# Camera担当ガイド

## 責任と編集場所

Cameraは撮影要求と左右画像のID・状態を管理し、保持と受信確認を扱う。実装は `cansat/development/src/CameraScaffold.cpp` の `CameraScaffold::update()`、宣言と保持状態は `cansat/development/include/CameraScaffold.h`。`.h` は宣言、`.cpp` は処理、`update` は繰り返し呼ばれる。進行中ID・重複対策はメンバーに保持し、`dt` は秒・正かつ有限で扱う。共有の `interfaces/include/ino/` と通信仕様を無断変更しない。

`CameraInputs.request` はoptionalの `CaptureRequest`（capture_id、timeout_ms）、`pair` はoptionalの左右 `ImageHandle`、`status` は有効性・空き数・受信状態。各 `metadata` はID、左右、取得Stamp、幅・高さ・形式・サイズなどを含み、`resource` は画像アクセス用。期限・ID・左右の一致、画像欠損、重複を確認する。`CameraOutputs.result` と `diagnostic` が応答で、初期 `diagnostic` は `NotImplemented`。画像の保持や送信完了は受信ACKと区別する。

実装順は要求の検証→ID管理→左右照合→保持→受信確認と解放。最初の小さな例は `!inputs.request` のとき既定出力を返すガード。長時間のI/Oをupdate内に直接詰め込まず、実カメラやWi-FiドライバーはIO層へ分離する。

## 試験・画面

[配布版の担当ブランチ](../setup/TEAM_QUICKSTART.md#利用する版を選ぶ)で、下の練習1をCPPと担当smokeテストに反映してから実行します。ビルドだけなら `bash scripts/build-module.sh camera` を使います。`test-module.sh` はビルドも行います。

```bash
bash scripts/test-module.sh camera
```

Lab「自律走行・降下・SIL」→「仮想センサー単独（外部ROS接続）」→「担当者別構成」で「Camera試験」を選び「起動」。別端末で `source scripts/sim-environment.sh`、`ino_sim_wait`、`bash scripts/run-module.sh camera`。詳細は[Camera独立試験](../setup/INO_SDK.md#cameraの独立試験)。`example` は疎通用、`template` は自分の実装。結果フォルダーの `module-events.jsonl` と左右画像でID・状態・Mock地上局の受信を確認する。Mock ACKは実機での保存保証ではない。「Gazebo 通し試験」で担当CPPを使うには[SDK MainとExternalの選択手順](../../tools/hybrid_trials/README.md#担当cppを試す)に従います。

## 練習問題と再実行

1. **目的**: 要求なしを扱う。**編集**: `CameraScaffold.cpp`。**入力**: 空のrequest。**出力**: 未実装の既定出力。**試験**: `tests/camera_smoke.cpp` と `bash scripts/test-module.sh camera`。**完了条件**: 架空の撮影完了を返さない。
2. **目的**: ペア照合。**編集**: 担当.cppと必要な担当.h。**入力**: ID一致、片側欠損、異ID、同じ要求の再送。**出力**: 状態・エラー。**試験**: 教材 `ino_training_examples` と担当テスト。**完了条件**: 正常・欠損・不一致・重複を区別できる。

画像がない場合はMock Cameraの準備、保持容量、IDと期限、同じROSドメインを確認する。[共通手順](README.md)と[試験ガイド](TESTING_GUIDE.md)にGit、IO分離とエラー対処がある。

編集を重ねるときは、対象のベンチと起動した担当プロセスを停止し、`bash scripts/test-module.sh camera` を再実行してから起動し直します。`run-module.sh` に再ビルド処理はありません。再試験の保存先を確認し、前回の入力・期待値・結果と比べます。標準通し試験はReference Main＋Mock Drive/Cameraで、編集した担当CPPは自動で差し替わりません。
