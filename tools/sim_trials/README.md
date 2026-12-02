# INØの高速数値試験

UbuntuのシステムPython、NumPy、PyYAML、C++17対応g++を使用。ROS、Gazebo、GUIは不要。担当コードをPCでビルド・実行するので、信頼できるソースのみ指定する。

```bash
/usr/bin/python3 tools/sim_trials/run.py --scenario crane --controller example --seed 27 --out /tmp/ino-example
/usr/bin/python3 tools/sim_trials/run.py --scenario sensor-faults --controller sdk --seed 27 --out /tmp/ino-main
/usr/bin/python3 tools/sim_trials/run.py --scenario no-release --controller reference --seed 27 --out /tmp/ino-evaluator
/usr/bin/python3 -m unittest discover -s tools/sim_trials -p test_trials.py
```

出力先は新しいディレクトリを指定する。 `sdk` は既存の `cansat/development/include/MainScaffold.h` を使い、配布時のTODOは判定を出さない。別の担当コードは同ヘッダーをベースにした信頼できる `.h` / `.hpp` のパスを `--controller` に指定する。 `example` は接続確認専用。 `reference` は時系列を固定した評価器のテストダブルで、意図的な誤検知・禁止要求を含む。いずれも本番判定の成績とは扱わない。

## 条件と拡張境界

`profiles/ino.json` は機体とセンサーの設定。質量・抗力・開傘設定は既存 `config/firmware/descent.yaml` の前提を再利用する。 `scenarios/crane.json` をコピーして任意のシナリオJSONにできる。 `release` は放出方式、 `field` は接地面、 `backend` は実行系、 `states` は判定対応を選ぶ欄。初期実装ではINØ・クレーン・平面・数値の組合せを提供する。別機体・ロケット放出・Gazebo・竹崎は後続。物理状態をセンサーへの入力と評価器の真値に分離し、担当Controllerの契約をバックエンド固定にしない。

固定シナリオは `crane`、 `sway`（放出前の揺れ）、 `opening`（急な開傘に伴うモデル抗力の変化）、 `low`、 `wind`、 `ring`（反発・振動）、 `sensor-faults`（GNSS・IMU・気圧）、 `no-release`、 `no-contact`。最後は接地処理を無効にする負例。実在する地形や機構を表さない。風と障害の乱数は単一Seedから設定する。反復は同じCLIに別のSeedと出力先を渡す。

クレーン待機中は正弦波の水平揺れを与える。放出後は既存の質点降下と段階開傘、接地時は交差の補間、接地後は短い衝撃パルス・鉛直反発・減衰振動・設定時間での静止を使う。IMUはENU加速度から重力ベクトルを引き、固定yawで機体軸（前・左・上）に変換した比力を使う。roll/pitch、角運動、ひも、傘布、接地剛性は未モデル化。角速度の真値はゼロで、センサー異常は注入可能。計測範囲は試験用の仮定。障害注入後にクリップし、飽和はCSVへ記録する。GNSSと気圧は局所近似と標準気圧式。

## SDK入力と評価

- センサー取得は1 ms格子で既存 `sensor_faults` の各チャンネル周期を適用。受信時刻は制御tickで初めて利用可能になった時刻で、鮮度の基準は取得時刻。 `SampleMeta.stamp` はSimulation、 `received_monotonic_ns` と `MainInputs.now` は試験内の仮想単調時計。 `dt` は固定制御周期で、実時間sleepは使わない。ホスト実時間は測定値として別に保存する。
- 数値センサーの `Source` は既存型の `ManualFixture`。IMUの有効値を比力として渡す。未取得や期限切れは `meta.valid` が偽。GNSS・気圧の数値を使う前にもこのフラグを確認する。
- SDKの `virtual_release_confirmed`、 `virtual_landing_confirmed`、 `virtual_deployment_confirmed` は偽のまま。放出・接地・静止の真値は入力に含めない。展開・走行は要求の有無と真値との位置関係を記録し、実行しない。既存のライブIPCとDrive安全ゲートはそのまま。
- 既定では `DESCENT` が放出・降下検知、 `LANDING_CHECK` が候補、 `SEPARATION` が着地確定。対応は `states` で変更できる。接地前の候補は早期として記録し、接地があるケースでは候補だけで誤確定には数えない。遅延は真値以降の最初の判定との差。早期イベントのみの場合も未検知を記録する。合意済みの許容遅延がないため結果は `not_scored`。

`result.json` はコミット・dirty状態・モデル版・機体設定・シナリオ・Seed・コードのハッシュ・周期・計測結果、 `sensors.csv` は入力、 `events.csv` は状態と要求、 `ground_truth.json` は評価専用の真値。 `trace_sha256` は入力・判定・真値から計算し、同一環境での再現比較に使う。Windowsネイティブ、別PC、Gazebo・竹崎を使う同一契約、実測による衝撃・反発の検証は今回未実施。

## 担当コードの接続と入力の読み方

1. `cansat/development/include/MainScaffold.h` を担当ヘッダーにコピーし、 `MainScaffold::update(const MainInputs&, float)` の中身を実装する。 `MainInputs`・ `MainOutputs` の宣言とクラス名を保つ。ヘッダーとそこから参照する実装だけでC++17としてコンパイルできる形にする。数値試験側が1個のControllerを構築し、全tickで再利用する。
2. `--controller /path/to/my_main.hpp`、シナリオ、Seed、新規出力先を指定する。例とReferenceは配線確認・評価器検証に使う。
3. `sensors.csv` と `events.csv` を時刻で照合し、 `result.json` の `evaluation` と `requests` で検知・誤検知・遅延・禁止要求を確認する。 `ground_truth.json` は試験後の照合用。 `times_s` は状態へ入るたびに記録し、同じ状態の継続は再判定に数えない。 `delay_s` は最初の真値以降の判定まで。真値が発生していないときの判定は誤検知で、未検知には数えない。

| CSVの列 | 読み方 |
|---|---|
| `<sensor>_sample_state` | `missing` は未受信、 `stale` は受信済みだが鮮度切れ、 `invalid` は鮮度内だが値の検証に失敗、 `valid` は利用可能。欠損や遅延で新規サンプルが来なくても、最後のサンプルが鮮度内なら `valid`。 |
| `<sensor>_stamp_ns`・ `<sensor>_received_ns`・ `<sensor>_seq` | 最後に渡せる状態になったサンプルの取得時刻・仮想受信時刻・連番。未受信では時刻欄は空、連番は0。 |
| `imu_*`・ `gnss_*`・ `barometer_*` の物理量 | 最後に届いた値。鮮度切れでも残り、未受信は空。IMUはクリップ後の値。 |
| `sdk_imu_*` | `ImuData` の6個の `optional<double>` に実際に入る値。無効・鮮度切れ・未受信は空。 |
| `sdk_gnss_*`・ `sdk_barometer_*` | SDKの緯度・経度・高度・気圧は非optional。初回受信前は0を渡し、無効・鮮度切れの受信済み値は保持する。常に `meta.valid`（GNSSは `fix` も）を確認して使う。気圧の温度、GNSSの速度・精度、姿勢推定値は今回未提供。 |

**IMU飽和**では、サンプルが鮮度内ならクリップ済みの比力・角速度と通常の有効性・時刻を受け取る。現在のSDK公開型に専用の飽和フラグはなく、数値試験の `imu_saturated` はCSVの診断情報。担当コードから、上限ちょうどの実値と上限で切られた値を区別したり、クリップ前の値を復元したりすることはできない。CSVのフラグは最後のサンプルを記述し、鮮度切れ時はSDK側の6値は空になる。試験レンジは機体プロファイルに記録する。

## 後続PR

先行配布の後に、複数シナリオ・Seedの一括実行、コンパイル済みC++ workerの再利用、検知率・誤検知率・未検知率・遅延分布の集計を進める。その上で、入力と判定のグラフ、担当コード版間の比較を追加する。Module Test LabへのGUI入口、Gazebo・竹崎の共通試験契約への接続は別PRで扱う。本番の落下・着地検知はMain担当者が実装する。
