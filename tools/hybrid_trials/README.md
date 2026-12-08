# B1 標準Gazebo・数値飛行の引継ぎ中間版

標準フィールドで数値飛行からGazebo走行へ引き継ぐ通し試験です。Reference MainかSDK Main、MockかExternalのDrive・Cameraを選択できます。

## 担当CPPを試す

1. `cansat/development/src/MainScaffold.cpp` を編集し、`bash scripts/test-module.sh main` とLabの「高速数値試験」でSDKを選んで入力と状態を確認します。
2. Labの「Gazebo 通し試験」で「Main Controller」を「SDK Main（担当CPP）」にし、Drive・CameraをMockにして「実行」を押します。CLIは下記です。Reference Mainを選ぶと既存の比較用処理が使われます。SDK Mainは実行ごとに同じ作業ツリーから `MainScaffold.cpp` をビルドします。
3. Main単独の確認後に、DriveかCameraを「External（担当CPP）」へ切り替えます。Driveは `DriveScaffold.cpp` から有効な `simulated_twist` を返し、Cameraは `CameraScaffold.cpp` で左右の取得結果を確認し、対応するIDに `Held` を返します。CAN、PWM、実機の撮影や転送は接続しません。分離・展開は仮想ベンチの機構モデルが引き続き管理します。

```bash
bash tools/hybrid_trials/run_reference.sh --controller sdk --out /tmp/ino-sdk-main-01
bash tools/hybrid_trials/run_reference.sh --controller sdk --drive external --camera external --out /tmp/ino-sdk-team-01
```

終了後に履歴から `result.json`、`spec.json`、入出力の `module-events.jsonl` を確認します。`controller-build.json` にGit HEAD、未コミットの有無、共有ソース・ヘッダーのSHA-256、コンパイル引数、実行バイナリのSHA-256を保存します。未コミットの変更を含む場合はHEADとソースハッシュを併記します。ビルド失敗は `build.log`、未実装は `result.json`、応答途絶と拒否の詳細は `resident-timing.jsonl` と各ログを確認します。

未実装が返った場合は安全停止し、失敗を記録します。担当実装でも物理引継ぎ、状態・通信期限、分離と展開、最後の新鮮な停止・ゴール観測を通過する必要があります。評価用の真値は担当コードへ渡しません。

## 初期試作の記録

## 実装済みの範囲

- `air.py` は既存 `tools/sim_trials` のクレーン・降下モデルと `sensor_faults` を使い、Gazeboの `/clock` で進める。センサーと評価用真値を分離する。
- `node.py` は既存 Module Bench を継承し、数値モデルの静止後にGazeboの機体位置を設定する。`handoff.py` はGazebo側の新鮮な位置・静止確認まで走行を禁止し、仮想分離・展開の順序と期限を管理する。
- `fields.py` は標準環境の仮の地理原点を持つ。竹崎の実地情報ではない。空中の姿勢・接地・機構は近似である。
- `module_bench.py` のタイマー参照は、HybridBenchが元の周期送信を安全に置き換えるために保持する。

## 確認済みと制限

Ubuntu 26.04 / ROS 2 Lyrical / Gazebo Jetty / Zenohで、Mainなし・走行なしの標準環境スモークを実施した。仮の放出高度0.5 m、上昇3秒、Seed 27、無風の数値モデルは地上待機→上昇→上空待機→降下→接地後→静止へ進み、Gazeboへの配置・静止確認後に地上状態へ移行した。仮のtrack幅0.2 m・半径0.05 mは接続スモーク用で実機仕様ではなく、走行していない。証跡は試験PCの `~/CanSat-INO/b1-evidence-air-20261204/`、地上開始の証跡は `~/CanSat-INO/b1-evidence-20261204/`。Zenohの `Received Data for unknown expr_id` とEGLデバイス権限警告が出ており、影響は未解明。

```bash
/usr/bin/python3 -m pytest -q tools/module_test_lab/tests/test_hybrid_air.py tools/module_test_lab/tests/test_hybrid_handoff.py
```

## 初期試作時点の課題（最新状況は後述）

1. ResidentのB1専用 `hybrid` モードに数値IMU・GNSS・気圧の追加入力、Main状態とController IDの出力、シミュレーション時刻からの `dt` を追加した。通信期限は従来どおりホスト単調時計。worker単体テスト済みだが、ROS経由で空中・地上を同じMainが動く実動確認は未実施。既存モードは維持する。
2. B1専用のPermitはControllerが出力したDescent、Separation状態を順に記録し、機構確認と併用する。物理引継ぎの独立ゲートと組み合わせた正常系・異常系の実動検証が必要。真値を担当コードへ送らない。
3. 既存Bridgeは時計停止や受信停止でControllerをリセットするため、低速Gazeboや切替中に状態が失われないか検証が必要。無通信時の停止を維持しながら同一Controllerの継続性を証明する。
4. 受信するMain状態・要求、セッション継続、機構の安全条件を正常系で接続し、意図しない再起動や安全停止を検出する。
5. 一貫起動ランナー、参考Main、実行結果とゴール検証、停止撮影、終了時の子プロセス停止を実装して、正常系を実動検証する。最初から本番Mainを完成させない。
6. Main・Drive・Cameraの外部実装への差し替え、時計異常・センサー途絶・再接続、GUI表示と別PC動作を検証する。B2・B3は後続。

この初期物理切替試験では外部Controllerを起動しておらず、着地判定、分離・展開、走行、撮影、ゴール、同一Controllerの状態継続は**未検証**。`completed` の結果を配布判定に使ってはいけない。

CIのホストPythonには `requirements-numerical.txt` のNumPyとPyYAMLが必要。Ubuntu amd64/arm64で共通の要件であり、GUIなし環境ではこのファイルだけを導入できる。arm64の実機確認は未実施。

## 2026-12-04 接続途中の検証

最新main a743a9fを作業ブランチへ統合済み。数値センサーを受け取るテストControllerを、ROSのResident BridgeとHybridBenchに接続した。数値飛行中からGazebo側への切替まで同一PID・Controller起動IDの出力を観測したが、テストControllerは安全停止を出しており、内部状態とセッションの完全な継続性は証明できていない。Reference正常系・走行・停止撮影は未実施。証跡は `~/CanSat-INO/b1-adapter-live-20261204/`。Zenoh `unknown expr_id` が発生している。

Finishedを受信した場合は、新鮮なGazebo真値による位置と停止の検証を追加した。許容距離は `goal_tolerance_m` として明示指定が必要で、未指定では成功しない。これはControllerへの入力でなく、結果の独立確認である。真値による完了確認の実動試験は未実施。

## 標準GazeboのReference正常系（試作）

```bash
bash tools/hybrid_trials/run_reference.sh --out "$HOME/ino-hybrid-trial-01"
# Gazebo画面を表示する場合は末尾に --gui を付ける
```

新規の出力ディレクトリを指定する。起動・所有プロセスの停止と、設定、ビルド・ROSログ、センサー・状態イベント、評価専用真値、画像、`result.json` を保存する。SIGINTは中断として記録する。これは標準フィールド、0.5m、無風、Seed 27、目標東0.25mの固定された試験例で、実機仕様や合格基準ではない。Mainは `controllers/reference_main.hpp`、Drive・Camera・地上局はMock。担当者の本番アルゴリズムは含まない。

Ubuntu 26.04 / Lyrical / Jetty / Zenohでこの1条件が完走し、Main状態はStandby→Descent→LandingCheck→Separation→Deployment→NavInit→Driving→Observation→Finished。全状態でController PID・起動ID・初期化世代およびBench IDは一致した。独立したGazebo真値で指定ゴール許容範囲内の停止を確認し、左右画像とMock Camera/地上局への引渡しを記録した。証跡は試験PCの `~/CanSat-INO/b1-reference-run-20261204f/`。ユーザー独自のMain・外部Drive/Camera、低速や途絶・再接続の異常系、別PC、arm64、実機の検証は未実施。

B1のBridgeは一時的に時計・入力が途切れた場合、保持中の指令を無効化し、Mainを更新せず内部状態を保持する。時計の逆行や発行元変更等は従来どおりリセット・安全停止し、HybridBenchは途中のController再初期化を失敗扱いにする。長時間停止と再接続の実機相当試験は未実施。
