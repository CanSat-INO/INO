# Main担当ガイド

## 責任と編集場所

Mainはセンサー入力からミッション状態を判断し、展開・走行・撮影・停止を要求する。まず `cansat/development/src/MainScaffold.cpp` の `MainScaffold::update()` を編集する。入力・出力の宣言と、呼出し間で保持する状態は `cansat/development/include/MainScaffold.h`。`.h` は宣言、`.cpp` は処理本体で、`update` は毎tick呼ばれる。`dt` は秒で、無効値や異常に大きい間隔を考慮する。Mainのメンバーに状態を持たせ、呼出しごとのローカル変数だけに頼らない。共有する `interfaces/include/ino/` は勝手に編集しない。

`MainInputs.sensors` はIMU（m/s²、rad/s）、GNSS（緯度経度deg、楕円体高m）、気圧Paなど。`meta.valid`、optional値、`received_monotonic_ns`、ClockDomainを確認し、未取得や期限切れを正常値とみなさない。`drive`・`camera` の `valid` も同様。`goal` はoptional。`MainOutputs` は `state`、`deploy`、`drive`、`capture`、`stop_request`、`diagnostic`。`inputs.makeDriveCommand` はセッション情報を含むが、別途安全ゲートが期限・順序・許可を検証する。Ground Truthや仮想確認フラグで本人の落下・着地判定を代替しない。

実装順は入力の検証→状態遷移→停止→落下・着地→展開→航法・撮影。最初の小さな例は、無効IMUで既定の `MainOutputs{}` を返し、それ以外でもまだ走行を出さないガードである。これは導入例であり完成した判定ではない。運用前は[安全条件](../setup/INO_SDK.md)を確認する。

## 試験・画面

[配布版の担当ブランチ](../setup/TEAM_QUICKSTART.md#利用する版を選ぶ)で、下の練習1をCPPと担当smokeテストに反映してから実行します。ビルドだけなら `bash scripts/build-module.sh main` を使います。`test-module.sh` はビルドも行います。

```bash
bash scripts/test-module.sh main
/usr/bin/python3 tools/sim_trials/run.py --controller sdk --scenario crane --seed 27 --out /tmp/ino-main-01
```

出力先は毎回新規にする。Labは「高速数値試験」→「Controller」で「SDK（担当者用）」→「シナリオ」で `crane` →「試験開始」。実行後は履歴を選び、「PNG・CSV・結果・ログ」で `result.json`、`sensors.csv`、`events.csv`、ログを開く。Exampleは疎通のみ、Referenceは参考、SDKが自分のコード。「Gazebo 通し試験」で担当CPPを使うには[SDK MainとExternalの選択手順](../../tools/hybrid_trials/README.md#担当cppを試す)に従います。担当ベンチは「自律走行・降下・SIL」→「仮想センサー単独（外部ROS接続）」→「担当者別構成」で「Main試験」を選び「起動」。Liveの担当ベンチでは、同じROSドメインの別端末で `source scripts/sim-environment.sh` と `ino_sim_wait` を実行し、`bash scripts/run-module.sh main` で担当ビルドを起動する。CLIの実行・保存先と判定の読み方は[試験ガイド](TESTING_GUIDE.md)。

## 練習問題と再実行

1. **目的**: 無効入力を拒否。**編集**: `MainScaffold.cpp`。**入力**: `sensors.imu.meta.valid=false`。**出力**: 走行無効・展開なし。**試験**: `tests/main_smoke.cpp` に追加し `bash scripts/test-module.sh main`。**完了条件**: 有効/無効の両ケースを明示して失敗なく実行。
2. **目的**: 状態を保持する練習。**編集**: `.h`に担当用状態、`.cpp`に更新処理。**入力**: 同一Controllerへの複数tick、`dt`秒。**出力**: 定義した状態遷移。**試験**: 複数回updateを呼び結果を検査。**完了条件**: 再生成前は保持され、再生成後は初期状態。基準時間は班で合意するまで仮値。

`undefined reference` はcppがリンクされているか、古い結果なら再ビルドしたか確認。Gitのブランチ・PR、IO分離、共通型の注意は[共通手順](README.md)、教材のテストと結果列は[試験ガイド](TESTING_GUIDE.md)。

編集を重ねるときは、対象のベンチと起動した担当プロセスを停止し、`bash scripts/test-module.sh main` を再実行してから起動し直します。`run-module.sh` に再ビルド処理はありません。再試験の保存先を確認し、前回の入力・期待値・結果と比べます。標準通し試験はReference Main＋Mock Drive/Cameraで、編集した担当CPPは自動で差し替わりません。
