# INØの高速数値試験

UbuntuのシステムPython、NumPy、PyYAML、C++17対応g++を使用。ROS、Gazebo、GUIは不要。グラフを出す場合はシステムPythonに `python3-matplotlib` を追加する。担当コードをPCでビルド・実行するので、信頼できるソースのみ指定する。

```bash
/usr/bin/python3 tools/sim_trials/run.py --scenario crane --controller example --seed 27 --out /tmp/ino-example
/usr/bin/python3 tools/sim_trials/run.py --scenario sensor-faults --controller sdk --seed 27 --out /tmp/ino-main
/usr/bin/python3 tools/sim_trials/run.py --scenario no-release --controller test-double --seed 27 --out /tmp/ino-evaluator
/usr/bin/python3 -m unittest discover -s tools/sim_trials -p test_trials.py
```

出力先は新しいディレクトリを指定する。 `sdk` は `cansat/development/include/MainScaffold.h` と `cansat/development/src/MainScaffold.cpp` を使い、配布時のTODOは判定を出さない。別の担当コードは同ヘッダーをベースにした信頼できる `.h` / `.hpp` のパスを `--controller` に指定する。 `example` は接続確認専用。 `test-double` は固定tickで状態を変更する評価器検証用で、意図的な誤検知・禁止要求を含む。旧CLIの `reference` は同じTest Doubleの別名。 `reference-mission` は正常クレーンシナリオ向けにセンサーだけで状態遷移する参考実装で、機器への出力要求は行わない。参考実装の数値は仮想条件に合わせた例であり、実機の閾値や合格基準には使わない。

## 条件と拡張境界

`profiles/ino.json` は機体とセンサーの設定。質量・抗力・開傘設定は既存 `config/firmware/descent.yaml` の前提を再利用する。 `scenarios/crane.json` をコピーして任意のシナリオJSONにできる。 `release` は放出方式、 `field` は接地面、 `backend` は実行系、 `states` は判定対応を選ぶ欄。初期実装ではINØ・クレーン・平面・数値の組合せを提供する。別機体・ロケット放出・Gazebo・竹崎は後続。物理状態をセンサーへの入力と評価器の真値に分離し、担当Controllerの契約をバックエンド固定にしない。

| シナリオ | 主な条件 |
|---|---|
| `crane` | 地上待機、上昇・加減速、上空待機、放出、降下、接地 |
| `ascent-stop` / `long-wait` | 上昇途中の急減速・停止・再開 / 長い上空待機 |
| `sway` / `opening` / `low` / `wind` | 水平揺れ / 急な開傘での抗力変化 / 低い放出高度 / 風と乱流 |
| `soft-landing` / `ring` | 小さい接地衝撃を模擬する長いパルス / 反発・振動 |
| `sensor-faults` | 放出・降下・接地周辺でGNSS・IMU・気圧の欠損、遅延等 |
| `no-release` / `no-contact` | 放出なし / 接地処理を無効にした負例 |

`release.lifts` の各行は `[開始秒, 終了秒, 高度増分m, 加速秒, 減速秒]`。区間列で上昇・急停止・再開を表す。地上・上昇区間・待機・放出を通じて位置と速度は連続。加速度は区間境界で段差があり、揺れは上昇開始後に水平正弦波へ移る近似。旧形式のカスタムJSONで `lifts` を省略すると、上空待機から始まる。 `ReleaseProfile` は放出時刻・高度、放出前の運動、フェーズを提供する。降下計算はこの実装から分離し、将来は別の放出方式を登録できる。風・障害の乱数は単一Seedから設定する。

放出後は既存の質点降下と段階開傘、接地時は交差の補間、接地後は短い衝撃パルス・鉛直反発・減衰振動・設定時間での静止を使う。開傘の衝撃は抗力変化の近似。弱い接地はパルス幅を長くしてピーク値を下げるケース。IMUはENU加速度から重力ベクトルを引き、固定yawで機体軸（前・左・上）に変換した比力を使う。roll/pitch、角運動、ひも、傘布、接地剛性は未モデル化。角速度の真値はゼロで、センサー異常は注入可能。計測範囲は試験用の仮定。障害注入後にクリップし、飽和はCSVへ記録する。GNSSと気圧は局所近似と標準気圧式。

## SDK入力と評価

- センサー取得は1 ms格子で既存 `sensor_faults` の各チャンネル周期を適用。受信時刻は制御tickで初めて利用可能になった時刻で、鮮度の基準は取得時刻。 `SampleMeta.stamp` はSimulation、 `received_monotonic_ns` と `MainInputs.now` は試験内の仮想単調時計。 `dt` は固定制御周期で、実時間sleepは使わない。ホスト実時間は測定値として別に保存する。
- 数値センサーの `Source` は既存型の `ManualFixture`。IMUの有効値を比力として渡す。未取得や期限切れは `meta.valid` が偽。GNSS・気圧の数値を使う前にもこのフラグを確認する。
- SDKの `virtual_release_confirmed`、 `virtual_landing_confirmed`、 `virtual_deployment_confirmed` は偽のまま。放出・接地・静止の真値は入力に含めない。展開・走行は要求の有無と真値との位置関係を記録し、実行しない。既存のライブIPCとDrive安全ゲートはそのまま。
- 既定では `DESCENT` が放出・降下検知、 `LANDING_CHECK` が候補、 `SEPARATION` が着地確定。対応は `states` で変更できる。接地前の候補は早期として記録し、接地があるケースでは候補だけで誤確定には数えない。遅延は真値以降の最初の判定との差。早期イベントのみの場合も未検知を記録する。合意済みの許容遅延がないため結果は `not_scored`。

`result.json` はコミット・dirty状態・モデル版・機体設定・シナリオ・Seed・コードのハッシュ・周期・計測結果、 `sensors.csv` は入力、 `events.csv` は状態と要求、 `ground_truth.json` は評価専用の真値。 `trace_sha256` は入力・判定・真値から計算（v2では真値時系列も含む）し、同一環境での再現比較に使う。Windowsネイティブ、別PC、Gazebo・竹崎を使う同一契約、実測による衝撃・反発の検証は今回未実施。

## 担当コードの接続と入力の読み方

1. 標準SDKは `cansat/development/src/MainScaffold.cpp` の `MainScaffold::update(const MainInputs&, float)` を編集する。宣言と担当の状態は対応する `include/MainScaffold.h` に置く。独自ヘッダーを指定する場合は、従来どおりヘッダー単独でC++17としてコンパイルできる形にする。数値CLIの独自複数.cpp指定は未対応。数値試験側が試験ごとに新規プロセスとControllerを作り、試験内の全tickで再利用する。
2. `--controller /path/to/my_main.hpp`、シナリオ、Seed、新規出力先を指定する。接続確認には `example`、評価器検証には `test-double`、正常系の参考には `reference-mission` を使う。
3. `sensors.csv` と `events.csv` を時刻で照合し、 `result.json` の `evaluation` と `requests` で検知・誤検知・遅延・禁止要求を確認する。 `ground_truth.json` は試験後の照合用。 `times_s` は状態へ入るたびに記録し、同じ状態の継続は再判定に数えない。 `delay_s` は最初の真値以降の判定まで。真値が発生していないときの判定は誤検知で、未検知には数えない。

| CSVの列 | 読み方 |
|---|---|
| `<sensor>_sample_state` | `missing` は未受信、 `stale` は受信済みだが鮮度切れ、 `invalid` は鮮度内だが値の検証に失敗、 `valid` は利用可能。欠損や遅延で新規サンプルが来なくても、最後のサンプルが鮮度内なら `valid`。 |
| `<sensor>_stamp_ns`・ `<sensor>_received_ns`・ `<sensor>_seq` | 最後に渡せる状態になったサンプルの取得時刻・仮想受信時刻・連番。未受信では時刻欄は空、連番は0。 |
| `imu_*`・ `gnss_*`・ `barometer_*` の物理量 | 最後に届いた値。鮮度切れでも残り、未受信は空。IMUはクリップ後の値。 |
| `sdk_imu_*` | `ImuData` の6個の `optional<double>` に実際に入る値。無効・鮮度切れ・未受信は空。 |
| `sdk_gnss_*`・ `sdk_barometer_*` | SDKの緯度・経度・高度・気圧は非optional。初回受信前は0を渡し、無効・鮮度切れの受信済み値は保持する。常に `meta.valid`（GNSSは `fix` も）を確認して使う。気圧の温度、GNSSの速度・精度、姿勢推定値は今回未提供。 |

**IMU飽和**では、サンプルが鮮度内ならクリップ済みの比力・角速度と通常の有効性・時刻を受け取る。現在のSDK公開型に専用の飽和フラグはなく、数値試験の `imu_saturated` はCSVの診断情報。担当コードから、上限ちょうどの実値と上限で切られた値を区別したり、クリップ前の値を復元したりすることはできない。CSVのフラグは最後のサンプルを記述し、鮮度切れ時はSDK側の6値は空になる。試験レンジは機体プロファイルに記録する。

## 一括実行とグラフ

```bash
/usr/bin/python3 tools/sim_trials/run.py --controller reference-mission \
  --scenario crane --scenario opening --seed 27 --seed 33 --out /tmp/ino-batch \
  --save-worker /tmp/ino-main-worker --plot

/usr/bin/python3 tools/sim_trials/run.py --worker /tmp/ino-main-worker \
  --scenario ascent-stop --out /tmp/ino-ascent --plot
```

複数の `--scenario` / `--seed` は指定順の直積になる。バッチは1回だけコンパイルして試験ごとにプロセスを起動する。保存したworkerは実行ファイルと同名の `.json` をセットで保管する。実行前にプロトコル版とバイナリのハッシュを照合し、結果にビルド時と実行時のコミットを記録する。保存したworkerはソースを編集しても自動再ビルドされない。互換なOS・アーキテクチャ・ランタイム上の信頼できるバイナリを指定する。

各試験は `trial-NNNN` に記録され、 `trials.csv` にケース・Seed・出力先・禁止要求数が並ぶ。 `summary.json` は全体とシナリオ単位の集計。検知・未検知率の分母は対応する真値が発生した試験数で、誤検知試験率の分母は全試験数。早期判定と未検知は同じ試験に記録され得る。遅延中央値と最近順位法p95は真値以降に検知した試験だけを対象とする。該当試験がない率・遅延は `null`。

`ground_truth.csv` は制御tickごとのフェーズ・高度・鉛直速度・加速度を記録する。 `--plot` はSDKに渡ったIMU比力と有効なGNSS高度・気圧、真値、Mainの状態遷移を `timeseries.png` に並べる。横軸はシミュレーション時刻。Controllerの標準出力・標準エラーは各試験の `controller.stdout.log` と `controller.stderr.log` に分かれ、評価器が読むtick応答は専用ファイルで受け取る。

## 後続PR

担当コードの版間比較、Module Test LabへのGUI入口、標準Gazebo・竹崎の共通試験契約への接続は後続。REGULUSの機体・ロケット放出は未実装。本番の落下・着地検知はMain担当者が実装する。

## 実行状態と中断

従来の引数と成功時のCSV・JSON・worker形式を利用できる。開始時に新規の出力フォルダを作り、そこへ [共通試験契約](../../docs/trial_contract.md) の `trial-run.json` を保存する。準備中に全シナリオ・Seedの設定とセンサー条件を検証してから、Controllerをビルドまたは読み込む。ビルドの出力は `build.log`、各試験の出力は従来どおり `controller.stdout.log` と `controller.stderr.log` を参照する。

```bash
/usr/bin/python3 tools/sim_trials/run.py --controller reference-mission \
  --scenario crane --seed 27 --seed 33 --out /tmp/ino-batch \
  --progress-jsonl --cancel-file /tmp/ino-batch-stop
```

- `--list-scenarios` は固定シナリオ名のJSON配列を返す。 `--project-id` を指定すると開始時のプロジェクトIDを記録する。プロジェクトの存在確認と保存場所の選択は呼び出し側が行う。
- `--progress-jsonl` は準備中・実行開始・個別試験完了・終了時に、実行記録のスナップショットを標準出力へ1行ずつ出す。標準エラーは診断に使用し、コンパイラ・Controllerの出力は進捗に混ぜない。 `finished_trials` は成果物を保存済みの試験数。
- Ctrl+C、SIGTERM、または指定したキャンセルファイルの作成で中断する。キャンセルファイルはCLIが削除しない。新しい実行では未作成のパスを指定する。正常終了は0、実行失敗は2、中断は130。
- Linux/WSLではコンパイラ・Controllerを独立プロセスグループで起動し、中断・タイムアウト時にグループへ終了を要求し、応答しなければ強制停止する。Windowsネイティブのプロセスツリー停止は未検証。信頼できる入力を想定しており、独自に別セッションを開くプログラムの隔離には使用できない。
- バッチでは `summary.json` と `trials.csv` に完了試験を逐次反映する。 `trial-run.json` の終了状態と完了件数で部分集計と最終集計を識別する。進行中の試験は `.incomplete-trial` に置き、失敗・中断時は完了済み成果物に含めずログを残す。OSによる即時強制停止や電源断では最後に保存できた状態が残る。
