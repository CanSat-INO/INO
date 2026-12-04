# CAN 担当者ガイド（STEP 12 draft 0.1 / STEP 13 提案）

**協議用です。実機送信・駆動は未承認です。** STEP 13 は未合意であり、オフラインモデルは本番仕様でも安全装置でもありません。Main・Drive・Camera と班長で仕様・互換性・安全条件を確認してから採用してください。

## 仕様の読み方

1. 最初に [MESSAGE_LAYOUT.md](MESSAGE_LAYOUT.md) の共通規則と担当メッセージを読む。各行の start bit、長さ、符号、倍率、値域、単位、予約値と送受信者を確認する。
2. [ino_can_draft.dbc](ino_can_draft.dbc) はビット配置の機械可読な draft。Classic CAN、標準 11 bit ID、DLC 8、Little Endian、500 kbps 暫定。値域は安全な駆動範囲を意味せず、DBC や生成 codec 単体では予約値・状態遷移・鮮度・安全条件を保証しない。
3. [STEP13_PROPOSAL.md](STEP13_PROPOSAL.md) と [実験モデルの制限](offline/README.md) を併読する。SessionTag や BootTag は完全な識別情報の代替ではない。CAN ACK はアプリの実行・成功・物理確認を意味しない。
4. [VERIFICATION.md](VERIFICATION.md) と下記の手順でオフライン試験する。テスト結果は実機の通信品質や安全性の証明ではない。

放出・着地が未確認なら分離・展開・走行を許可しない。停止は走行権限を与えず、Heartbeat は Lease を延長しない。再起動後は実際の状態を確認する。0x040–0x07F は予約であり、未定義 ID は送信しない。

## メッセージ一覧

全件 draft、DLC 8。送信元は DBC の定義。受信先・全信号・詳細条件は MESSAGE_LAYOUT を参照。

| ID | 名前 | 送信元 | 主な用途 |
|---|---|---|---|
| 0x010 | EmergencyStop | Main | 非常停止 |
| 0x011 | DriveStop | Main | 通常停止 |
| 0x021 / 0x022 | DriveCriticalFault / CameraCriticalFault | Drive / Camera | 重大異常通知 |
| 0x080 | DriveLease | Drive | 走行権限の候補 |
| 0x081 / 0x082 | DriveArmRequest / DriveArmResult | Main / Drive | アーム要求・結果 |
| 0x083 | CameraEventLease | Camera | Camera イベント権限の候補 |
| 0x100 | DriveCommand | Main | 速度指令 |
| 0x110 | DriveStatus | Drive | 走行状態 |
| 0x111 | TrackVelocity | Drive | 履帯相当速度 |
| 0x112 / 0x113 | EncoderCountLeft / EncoderCountRight | Drive | 左右エンコーダ |
| 0x114 | DriveCommandAck | Drive | 指令の受付・拒否観測 |
| 0x200 / 0x201 | DeployPrepare / DeployCommand | Main | 展開準備要求・コミット |
| 0x208 / 0x210 | DeployPermit / DeployResult | Drive | 展開許可・結果 |
| 0x220 | MissionStatus | Main | ミッション状態の観測 |
| 0x300 / 0x301 / 0x302 | CaptureCommand / CaptureCancel / CaptureRelease | Main | 撮影・中止・解放 |
| 0x310 / 0x311 | CaptureResult / CameraStatus | Camera | 撮影結果・カメラ状態 |
| 0x320 | ImageTransferStatus | Camera | 画像転送・保存 ACK の状態 |
| 0x410 / 0x420 | DrivePowerStatus / CameraPowerStatus | Drive / Camera | 電源診断 |
| 0x701 / 0x702 / 0x703 | MainHeartbeat / DriveHeartbeat / CameraHeartbeat | Main / Drive / Camera | 生存状態の観測 |

## オフライン試験

リポジトリのチェックアウトを使用し、以下はリポジトリのルートから開始する。Python 3.12、pip、ネット接続（初回依存インストール時）が必要。CI は Windows・macOS・Ubuntu で Python 3.12 を使用。Python 仮想環境は任意の場所に作ってよい。出力先の既存ファイルは上書きされるので、保存したい結果とは別名にする。

### Windows（PowerShell）

```powershell
cd interfaces/can
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe check_dbc.py
.\.venv\Scripts\python.exe verify_draft.py
.\.venv\Scripts\python.exe -m unittest discover -s offline -p 'test_*.py' -v
.\.venv\Scripts\python.exe offline/sim.py offline/example.json --output result.json
```

### macOS（Terminal）

```sh
cd interfaces/can
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python check_dbc.py
.venv/bin/python verify_draft.py
.venv/bin/python -m unittest discover -s offline -p 'test_*.py' -v
.venv/bin/python offline/sim.py offline/example.json --output result.json
```

### Ubuntu（Terminal）

```sh
cd interfaces/can
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python check_dbc.py
.venv/bin/python verify_draft.py
.venv/bin/python -m unittest discover -s offline -p 'test_*.py' -v
.venv/bin/python offline/sim.py offline/example.json --output result.json
```

Ubuntu で venv の作成に失敗した場合は、使用する Python 3.12 の venv パッケージを環境に用意する。codec 生成と C/C++ 試験は [VERIFICATION.md](VERIFICATION.md) を参照。仮想環境や `result.json` は成果物としてコミットしない。

## 配布準備担当への CLI 契約（現状の観測、将来の安定 API ではない）

CanSat Lab 連携は後続。現段階の呼び出し形は `python interfaces/can/offline/sim.py <scenario.json> --output <result.json>`。入力・出力パスはプロセスの作業ディレクトリから解決される。スクリプトの位置を基準に `../ino_can_draft.dbc` を読むため、配布時は `offline/sim.py` と DBC の相対配置を保持する。Python 3.12 と `interfaces/can/requirements.txt` の `cantools==45.3.0` およびその依存が必要。ROS・Gazebo・SocketCAN・CAN アダプタは不要。

入力は UTF-8 JSON のオブジェクトで `seed` と順序付き `actions` を含む。例と対応する操作は [offline/example.json](offline/example.json) と [offline/sim.py](offline/sim.py) を参照。`advance` が仮想時刻を進め、`send` の `drop`・`delay_ms`・`duplicates` で明示的に障害を指定する。seed は保存されるが、現在は障害の乱数生成に使用されない。

成功時は UTF-8 JSON を指定先に書き、`seed`、入力全体の `input`、時刻付き `events`、未配送件数 `pending` を返す。フレームのログにはメッセージ名、hex、受信時の復号信号が含まれる。イベントごとに含まれる項目は異なる。終了コード 0 は CLI 実行成功を示すだけで、すべての指令が受理されたことや安全性を意味しない。入力不正やファイル・依存エラーは非ゼロ終了となり得るが、エラー形式・コード分類は未定。出力は上書きされ、原子的書き込みやスキーマ版・後方互換性は保証されない。連携側は一意な出力パスを指定し、終了コードとログを確認し、固定 API として依存する前に版管理・エラー契約・配布方法を協議する。

## STEP 13：班員間で決める事項

- **Main・Drive・Camera・班長**：Mission ID、双方の完全 Boot ID、プロトコル版と役割の照合手順、SessionTag 発行・衝突対策、互換性と確立失敗時の動作。
- **Main・Drive・Camera**：LeaseToken / PermitToken の発行主体、期限、重複・重複期間、失効、有限幅の枯渇、電源断を含む再利用防止と永続化失敗時の停止。
- **Main・Drive・Camera**：イベント ID、再送間隔・回数、アプリ ACK・結果、同一 ID の異なる内容の拒否、結果の保存期間と重複時の応答。CAN ACK と区別する。
- **Main・Drive・班長**：Prepare / Permit / Commit / Result の状態遷移、Permit の一回消費と結果消失時の再照会、放出・着地・展開の現物確認と再起動後の不明状態の扱い。
- **全担当**：途絶・期限切れ・再起動・旧セッションの拒否、キュー破棄、非常停止ラッチの保存、解除権限・物理確認・新規アームと新規指令の条件。
- **全担当**：予約 ID の割当、ISO-TP と専用分割方式の採否、バス負荷・優先度・メモリ・タイムアウト・互換性・ライセンス。0x040–0x043 は候補であり採用済みではない。
- **各担当**：SDK 型との明示変換、ID 幅、時刻の時計領域、未定義 enum と予約値、速度・機器・周期・閾値の決定と検証。未確定値を実機設定値としない。

実験モデルは一部のセッション・物理確認・許可発行を直接操作として模擬する。重複展開は結果再送ではなく拒否し、再起動ではトークン履歴などが保存されたと仮定する。これらは合意事項でも実際の永続化の証明でもない。
