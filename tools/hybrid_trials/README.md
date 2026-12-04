# B1 標準Gazebo・数値飛行の引継ぎ中間版

**未完成。** 本ディレクトリは既存の未コミットB1成果を保護した中間版で、起動からゴールまでの通しミッションではない。本番担当コードのアルゴリズムや実機性能を保証しない。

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

## 再開時の必須作業

1. ResidentのB1専用 `hybrid` モードに数値IMU・GNSS・気圧の追加入力、Main状態とController IDの出力、シミュレーション時刻からの `dt` を追加した。通信期限は従来どおりホスト単調時計。worker単体テスト済みだが、ROS経由で空中・地上を同じMainが動く実動確認は未実施。既存モードは維持する。
2. B1専用のPermitはControllerが出力したDescent、Separation状態を順に記録し、機構確認と併用する。物理引継ぎの独立ゲートと組み合わせた正常系・異常系の実動検証が必要。真値を担当コードへ送らない。
3. 既存Bridgeは時計停止や受信停止でControllerをリセットするため、低速Gazeboや切替中に状態が失われないか検証が必要。無通信時の停止を維持しながら同一Controllerの継続性を証明する。
4. 受信するMain状態・要求、セッション継続、機構の安全条件を正常系で接続し、意図しない再起動や安全停止を検出する。
5. 一貫起動ランナー、参考Main、実行結果とゴール検証、停止撮影、終了時の子プロセス停止を実装して、正常系を実動検証する。最初から本番Mainを完成させない。
6. Main・Drive・Cameraの外部実装への差し替え、時計異常・センサー途絶・再接続、GUI表示と別PC動作を検証する。B2・B3は後続。

物理引継ぎの実動確認では外部Controllerを起動しておらず、着地判定、分離・展開、走行、撮影、ゴール、同一Controllerの状態継続は**未検証**。`completed` の結果を配布判定に使ってはいけない。

CIのホストPythonには `requirements-numerical.txt` のNumPyとPyYAMLが必要。Ubuntu amd64/arm64で共通の要件であり、GUIなし環境ではこのファイルだけを導入できる。arm64の実機確認は未実施。

## 2026-12-04 接続途中の検証

最新main a743a9fを作業ブランチへ統合済み。数値センサーを受け取るテストControllerを、ROSのResident BridgeとHybridBenchに接続した。数値飛行中からGazebo側への切替まで同一PID・Controller起動IDの出力を観測したが、テストControllerは安全停止を出しており、内部状態とセッションの完全な継続性は証明できていない。Reference正常系・走行・停止撮影は未実施。証跡は `~/CanSat-INO/b1-adapter-live-20261204/`。Zenoh `unknown expr_id` が発生している。

Finishedを受信した場合は、新鮮なGazebo真値による位置と停止の検証を追加した。許容距離は `goal_tolerance_m` として明示指定が必要で、未指定では成功しない。これはControllerへの入力でなく、結果の独立確認である。真値による完了確認の実動試験は未実施。
