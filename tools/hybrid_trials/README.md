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

1. 既存 `examples/module_adapters/resident.py` / `resident.cpp` は数値IMUを拒否し、数値GNSSと気圧もMainへ十分渡さない。出所と時刻を区別した互換入力を追加し、真値をControllerに流さない。
2. HybridBenchは `mission_status` を要求するが既存Resident出力はその契約を満たさない。状態・セッション・Controllerの継続性を追跡できる接続を実装する。
3. Residentの制御 `dt` は現在ホスト単調時計から計算される。Gazebo時刻に基づくController制御時刻と、通信期限に使うホスト単調時計を分離して継続させる。
4. Residentの既存DrivePermitは仮想放出・着地確認を要求する。シミュレーターのGround Truthをその値に流し込まず、担当コードの判定と独立した物理安全ゲートの両方を満たすよう接続する。既存の期限・停止ゲートを弱めない。
5. 一貫起動ランナー、参考Main、実行結果とゴール検証、停止撮影、終了時の子プロセス停止を実装して、正常系を実動検証する。最初から本番Mainを完成させない。
6. Main・Drive・Cameraの外部実装への差し替え、時計異常・センサー途絶・再接続、GUI表示と別PC動作を検証する。B2・B3は後続。

現在は外部Controllerを起動しておらず、着地判定、分離・展開、走行、撮影、ゴール、同一Controllerの状態継続は**未検証**。`completed` の結果を配布判定に使ってはいけない。
