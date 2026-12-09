# Drive担当ガイド

## 責任と編集場所

Driveは期限内の走行指令を検証し、仮想または実機の駆動に必要な出力を計算する。実装は `cansat/development/src/DriveScaffold.cpp` の `DriveScaffold::update()`、宣言と保持状態は `cansat/development/include/DriveScaffold.h`。`.h` は宣言、`.cpp` は処理、`update` は繰り返し呼ばれる。左右制御の状態はメンバーで保持し、`dt` は秒・正かつ有限で扱う。共有の `interfaces/include/ino/` や通信仕様は関係者と相談せず変更しない。

`DriveInputs.command` はoptionalで、`linear_mps` はm/s、`angular_radps` はrad/s。セッション・時刻・期限・順序を確認する。`settings.track_width_m` や速度上限は仮想機体値であり実機値とは限らない。`encoder` は `meta.valid` とoptionalを確認し、仮想履帯速度・積分量と実機エンコーダーの回転数・カウントを混同しない。`DriveOutputs.target_mps`、`motor_pwm`、`simulated_twist` はoptional、`diagnostic` は既定 `NotImplemented`。安全ゲートを通らない出力は使えない。

この開発候補は、ベンチの安全ゲートが受理した指令から時刻・期限・速度上限・トレッド幅を検査し、目標左右速度と仮想Twistを返します。モーターPWM・エンコーダー制御は今後の担当範囲です。最初の例は `!inputs.command` なら既定出力を返すガード。これだけで実機の停止やPIDを実装したことにはならない。実機ドライバーは別IO層へ置く。

## 試験・画面

[配布版の担当ブランチ](../setup/TEAM_QUICKSTART.md#利用する版を選ぶ)で、下の練習1をCPPと担当smokeテストに反映してから実行します。ビルドだけなら `bash scripts/build-module.sh drive` を使います。`test-module.sh` はビルドも行います。

```bash
bash scripts/test-module.sh drive
```

Lab「自律走行・降下・SIL」→「仮想センサー単独（外部ROS接続）」→「担当者別構成」で「Drive試験」を選び「起動」。別端末で `source scripts/sim-environment.sh`、`ino_sim_wait`、`bash scripts/run-module.sh drive`。起動ログに出る `ROS_DOMAIN_ID` を別端末にも設定してから環境を読み込む。シナリオ入力と詳しい確認は[担当別ベンチ](../setup/MODULE_BENCH.md)と[SDKガイド](../setup/INO_SDK.md)。`example` は固定の接続確認、引数なしの `template` が担当コード。実行結果の `module-events.jsonl`・ログで要求、応答、停止を確認する。「Gazebo 通し試験」で担当CPPを使うには[SDK MainとExternalの選択手順](../../tools/hybrid_trials/README.md#担当cppを試す)に従います。

## 練習問題と再実行

1. **目的**: 指令欠損時の安全な既定出力。**編集**: `DriveScaffold.cpp`。**入力**: 空の `command`。**出力**: 駆動対象なし。**試験**: `tests/drive_smoke.cpp`、`bash scripts/test-module.sh drive`。**完了条件**: 欠損時に有効な駆動出力が生成されない。
2. **目的**: 仮の左右速度を計算し制限する。**編集**: 担当.cppと必要な担当.h。**入力**: 仮のv、ω、幅、上限。**出力**: 左右速度。**試験**: 教材の `ino_training_examples` と担当テストで直進・旋回・上限・期限切れを比較。**完了条件**: 仮定と単位を記録し、異常入力で停止。数値は実機値にしない。

出力が動かない場合はビルド後の再起動、同じROSドメイン、期限・セッション・展開ゲートを確認する。[共通手順](README.md)と[試験ガイド](TESTING_GUIDE.md)にGit、IO分離とエラー対処がある。

編集を重ねるときは、対象のベンチと起動した担当プロセスを停止し、`bash scripts/test-module.sh drive` を再実行してから起動し直します。`run-module.sh` に再ビルド処理はありません。再試験の保存先を確認し、前回の入力・期待値・結果と比べます。標準通し試験はReference Main＋Mock Drive/Cameraで、編集した担当CPPは自動で差し替わりません。
