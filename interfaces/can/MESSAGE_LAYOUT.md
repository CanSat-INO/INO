# INØ CAN Protocol — STEP 12 draft 0.1

**設計協議用。実機送信・駆動は禁止。** STEP 13のセッション・再送・安全条件を確定するまで凍結しない。

基準: INO main 67cbea7 の interfaces/include/ino/types.hpp。Classic CAN / 11-bit / 500 kbps 暫定 / 全フレーム DLC=8 / Intel little endian。

0x040–0x07F は起動セッション管理用に予約。ISO-TP（候補 0x040 Main→Drive、0x041 Drive→Main、0x042 Main→Camera、0x043 Camera→Main）または専用分割フレームの詳細は STEP 13。DBCに未定義の予約IDは送信不可。

## 共通規則

- SessionTag は受信側発行の非ゼロ32bit識別子。Main–Drive と Main–Camera のセッションを個別管理。Mission/双方Boot IDの完全値とプロトコル版をセッション確立で結び付ける。BootTagは観測用のみ。
- LeaseToken/PermitToken は受信側の単調時計で失効する非ゼロ32bit識別子。再起動をまたぐ再利用防止（永続カウンタの範囲予約等）、旧セッション拒否、キュー排出、アームの条件をSTEP 13で設計。認証や暗号化ではない。
- DriveLease 100msごと発行候補、有効期間300ms（発行から）。CameraEventLease 200msごと、有効期間1000ms候補。新旧許可の切替・重複・復帰条件はSTEP 13で確定。受信時から有効期間を再スタートしない。
- DriveCommand は許可内で1..255の連番。周回禁止。停止は別フレーム。正常停止後は保留指令破棄、新規許可と新規指令が必要。非常停止はラッチ。通常停止・非常停止フレームには走行許可機能を持たせない。
- 量子化はraw整数に変換してからpack。非有限値・範囲外・不正な予約値を拒否。実機速度上限は別途設定し未設定なら走行禁止。DBC上の表現範囲は許容速度ではない。
- イベントIDは同一セッション内の非ゼロ16bit。周回前に安全にセッション更新。重複は結果を返し再実行しない。展開はPrepare→Permit→Commit→Result。物理状態不明の再起動では再展開しない。
- CaptureCommandのTimeout100msは100ms単位の処理期限。受信側イベント許可の期限と別。Cancel/Releaseも新鮮な許可を要求し、Releaseは保存ACK確認または明示的廃棄規則を満たす場合のみ。
- 周期データの受信時刻と測定時刻は別。サンプル連番は観測用で周回許容、欠落や長時間の途絶は無効扱い。EncoderCountは同一サンプル連番で対にし、24bit周回は既知の最大変化・欠落限界内でのみ復元。
- CAN ACKはアプリケーション成功を意味しない。予約bitは0、未定義列挙値は原則拒否/Unknown扱い。エラー値は明示変換しC++ enumを直接castしない。Heartbeatは駆動許可を延長しない。
- 全フレームのDLC・ID・標準データフレーム形式・値域・状態遷移を検査する。停止系はセッション異常で停止を妨げない設計をSTEP 13で詳細化。
- 現行SDK DriveGateは同一ホストの時刻照合に依存する。CAN受信時刻を偽の送信時刻として埋めない。実機側はleaseベースの鮮度判定が別途必要。

## メッセージ詳細

### 0x010 EmergencyStop
Main → Drive, Camera / DLC 8 / イベント
Stop-only; never authorizes motion. Invalid session must not prevent a well-formed stop.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| StopEventId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  |  |
| Reason | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| Reserved | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | Transmit zero; reject on nonzero except fail-safe stop. |

Reason: 0=Normal, 1=Safe, 2=Emergency, 3=Finished

### 0x011 DriveStop
Main → Drive / DLC 8 / イベント
Stop-only; never authorizes motion. Invalid session must not prevent a well-formed stop.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| StopEventId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  |  |
| Reason | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| Reserved | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | Transmit zero; reject on nonzero except fail-safe stop. |

Reason: 0=Normal, 1=Safe, 2=Emergency, 3=Finished

### 0x021 DriveCriticalFault
Drive → Main / DLC 8 / イベント
Critical fault assertion. Not a fault-clear message.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| FaultEventId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  |  |
| ErrorCode | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| Severity | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |

ErrorCode: 0=None, 1=NotImplemented, 2=SensorTimeout, 3=GnssInvalid, 4=AttitudeInvalid, 5=EncoderFault, 6=MotorStall, 7=Overcurrent, 8=DeploymentFailed, 9=CaptureFailed, 10=StereoPairInvalid, 11=BufferFull, 12=CanTimeout, 13=WifiDisconnected, 14=StaleCommand, 15=ProtocolMismatch, 16=UnexpectedReboot, 17=InvalidConfiguration, 18=ClockReset, 19=InvalidCommand, 20=Cancelled, 255=Unknown

Severity: 0=Info, 1=Warning, 2=Error, 3=Critical

### 0x022 CameraCriticalFault
Camera → Main / DLC 8 / イベント
Critical fault assertion. Not a fault-clear message.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| FaultEventId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  |  |
| ErrorCode | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| Severity | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |

ErrorCode: 0=None, 1=NotImplemented, 2=SensorTimeout, 3=GnssInvalid, 4=AttitudeInvalid, 5=EncoderFault, 6=MotorStall, 7=Overcurrent, 8=DeploymentFailed, 9=CaptureFailed, 10=StereoPairInvalid, 11=BufferFull, 12=CanTimeout, 13=WifiDisconnected, 14=StaleCommand, 15=ProtocolMismatch, 16=UnexpectedReboot, 17=InvalidConfiguration, 18=ClockReset, 19=InvalidCommand, 20=Cancelled, 255=Unknown

Severity: 0=Info, 1=Warning, 2=Error, 3=Critical

### 0x080 DriveLease
Drive → Main / DLC 8 / 100 ms
Proposed 300 ms receiver-clock motion lease; issue only when armed and permitted.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| LeaseToken | 32 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Nonzero, not reused. |

### 0x081 DriveArmRequest
Main → Drive / DLC 8 / イベント
Requests arming, not motion; local interlocks decide.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| RequestId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  | Nonzero ID; no wrap within session. |
| ArmFlags | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | bit0 arm request; other bits zero. |
| Reserved | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | Transmit zero; reject on nonzero except fail-safe stop. |

### 0x082 DriveArmResult
Drive → Main / DLC 8 / イベント
Application response to arm request.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| RequestId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  | Nonzero ID; no wrap within session. |
| State | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| ErrorCode | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |

State: 0=Pending, 1=Accepted, 2=Running, 3=Acquired, 4=Held, 5=Transferred, 6=Complete, 7=Failed

ErrorCode: 0=None, 1=NotImplemented, 2=SensorTimeout, 3=GnssInvalid, 4=AttitudeInvalid, 5=EncoderFault, 6=MotorStall, 7=Overcurrent, 8=DeploymentFailed, 9=CaptureFailed, 10=StereoPairInvalid, 11=BufferFull, 12=CanTimeout, 13=WifiDisconnected, 14=StaleCommand, 15=ProtocolMismatch, 16=UnexpectedReboot, 17=InvalidConfiguration, 18=ClockReset, 19=InvalidCommand, 20=Cancelled, 255=Unknown

### 0x083 CameraEventLease
Camera → Main / DLC 8 / 200 ms
Proposed 1000 ms receiver-clock event lease; no motion authority.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| LeaseToken | 32 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  |  |

### 0x100 DriveCommand
Main → Drive / DLC 8 / 50 ms
Use receiver-issued live lease. No enable bit: stop uses DriveStop, zero twist is allowed.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| LinearVelocity | 0 | 12 | signed | 0.001 / 0 | -2.047 ～ 2.047 | m/s | Raw -2048 prohibited. |
| AngularVelocity | 12 | 12 | signed | 0.005 / 0 | -10.235 ～ 10.235 | rad/s | Raw -2048 prohibited. |
| Sequence | 24 | 8 | unsigned | 1 / 0 | 1 ～ 255 |  | 1..255, strictly increasing within lease; no wrap. |
| LeaseToken | 32 | 32 | unsigned | 1 / 0 | 1 ～ 4294967295 |  |  |

### 0x110 DriveStatus
Drive → Main / DLC 8 / 50 ms
Observation only; no permission extension.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| SampleSequence | 32 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| Flags | 40 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | b0 moving b1 moving_valid b2 deployed b3 deployed_valid b4 armed b5 fault_active b6-b7 reserved. |
| StopState | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| ErrorCode | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |

StopState: 0=Normal, 1=Safe, 2=Emergency, 3=Finished, 255=Unknown

ErrorCode: 0=None, 1=NotImplemented, 2=SensorTimeout, 3=GnssInvalid, 4=AttitudeInvalid, 5=EncoderFault, 6=MotorStall, 7=Overcurrent, 8=DeploymentFailed, 9=CaptureFailed, 10=StereoPairInvalid, 11=BufferFull, 12=CanTimeout, 13=WifiDisconnected, 14=StaleCommand, 15=ProtocolMismatch, 16=UnexpectedReboot, 17=InvalidConfiguration, 18=ClockReset, 19=InvalidCommand, 20=Cancelled, 255=Unknown

### 0x111 TrackVelocity
Drive → Main / DLC 8 / 50 ms
Estimated/measured belt-equivalent velocity, not ground velocity.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| LeftVelocity | 32 | 12 | signed | 0.001 / 0 | -2.048 ～ 2.047 | m/s | Raw -2048 unavailable. |
| RightVelocity | 44 | 12 | signed | 0.001 / 0 | -2.048 ～ 2.047 | m/s | Raw -2048 unavailable. |
| SampleSequence | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |

### 0x112 EncoderCountLeft
Drive → Main / DLC 8 / 100 ms
Optional. Actual encoder count modulo 2^24; send only valid measured count. Same sample sequence for paired snapshot.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| CountModulo | 32 | 24 | unsigned | 1 / 0 | 0 ～ 16777215 | count |  |
| SampleSequence | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |

### 0x113 EncoderCountRight
Drive → Main / DLC 8 / 100 ms
Optional. Actual encoder count modulo 2^24; send only valid measured count. Same sample sequence for paired snapshot.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| CountModulo | 32 | 24 | unsigned | 1 / 0 | 0 ～ 16777215 | count |  |
| SampleSequence | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |

### 0x114 DriveCommandAck
Drive → Main / DLC 8 / 50 ms
Latest accepted/rejected command observation; not a motion grant.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| LeaseToken | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  |  |
| Sequence | 32 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| Result | 40 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| ErrorCode | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| Reserved | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | Transmit zero; reject on nonzero except fail-safe stop. |

Result: 0=Unknown, 1=Accepted, 2=Rejected

ErrorCode: 0=None, 1=NotImplemented, 2=SensorTimeout, 3=GnssInvalid, 4=AttitudeInvalid, 5=EncoderFault, 6=MotorStall, 7=Overcurrent, 8=DeploymentFailed, 9=CaptureFailed, 10=StereoPairInvalid, 11=BufferFull, 12=CanTimeout, 13=WifiDisconnected, 14=StaleCommand, 15=ProtocolMismatch, 16=UnexpectedReboot, 17=InvalidConfiguration, 18=ClockReset, 19=InvalidCommand, 20=Cancelled, 255=Unknown

### 0x200 DeployPrepare
Main → Drive / DLC 8 / イベント
Request single-use deployment authorization. No actuation.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| RequestId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  | Nonzero ID; no wrap within session. |
| Flags | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | b0 release confirmed by Main b1 landing confirmed by Main; not sufficient for local interlock. |
| Reserved | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | Transmit zero; reject on nonzero except fail-safe stop. |

### 0x201 DeployCommand
Main → Drive / DLC 8 / イベント
Commit deployment only with fresh single-use permit bound to session and request.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| PermitToken | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  |  |
| RequestId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  | Nonzero ID; no wrap within session. |
| Reserved | 48 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  |  |

### 0x208 DeployPermit
Drive → Main / DLC 8 / イベント
Single-use authorization; local receiver clock sets expiry. Request ID binds to one current session.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| PermitToken | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  |  |
| RequestId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  | Nonzero ID; no wrap within session. |
| LifetimeMs | 48 | 16 | unsigned | 1 / 0 | 0 ～ 65535 | ms | Provisional; Step 13 determines bounds. |

### 0x210 DeployResult
Drive → Main / DLC 8 / イベント
Application state; physical confirmation distinct.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| RequestId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  | Nonzero ID; no wrap within session. |
| State | 48 | 7 | unsigned | 1 / 0 | 0 ～ 127 |  |  |
| PhysicallyConfirmed | 55 | 1 | unsigned | 1 / 0 | 0 ～ 1 |  |  |
| ErrorCode | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |

State: 0=Pending, 1=Accepted, 2=Running, 3=Acquired, 4=Held, 5=Transferred, 6=Complete, 7=Failed

ErrorCode: 0=None, 1=NotImplemented, 2=SensorTimeout, 3=GnssInvalid, 4=AttitudeInvalid, 5=EncoderFault, 6=MotorStall, 7=Overcurrent, 8=DeploymentFailed, 9=CaptureFailed, 10=StereoPairInvalid, 11=BufferFull, 12=CanTimeout, 13=WifiDisconnected, 14=StaleCommand, 15=ProtocolMismatch, 16=UnexpectedReboot, 17=InvalidConfiguration, 18=ClockReset, 19=InvalidCommand, 20=Cancelled, 255=Unknown

### 0x220 MissionStatus
Main → Drive, Camera / DLC 8 / 200 ms
Observation only, not an arm or deployment grant.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| BootTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Observational low 32 bits of boot identity; not a session credential. |
| SampleSequence | 32 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| Mode | 40 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| MissionState | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| Flags | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | b0 release b1 landing b2 separation b3 deployment confirmed; b4-b7 reserved; 0 means not confirmed. |

Mode: 0=Basic, 1=Mapping, 2=MappingWait, 3=TerrainNav

MissionState: 0=Boot, 1=Standby, 2=Descent, 3=LandingCheck, 4=Separation, 5=Deployment, 6=NavInit, 7=Driving, 8=Observation, 9=NavUpdate, 10=Finished, 11=Recovering, 12=SafeStop

### 0x300 CaptureCommand
Main → Camera / DLC 8 / イベント
Capture start with live Camera event lease. Deadline after acceptance is separate from lease expiry.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| LeaseToken | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  |  |
| CaptureId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  | Nonzero ID; no wrap within session. |
| Timeout100ms | 48 | 8 | unsigned | 100 / 0 | 100 ～ 15000 | ms |  |
| SettingsId | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | 0 default; other values require agreed profile table. |

### 0x301 CaptureCancel
Main → Camera / DLC 8 / イベント
Uses a current Camera event lease. Release requires verified saved ACK or separately authorized discard policy.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| LeaseToken | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  |  |
| CaptureId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  | Nonzero ID; no wrap within session. |
| Reserved | 48 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  |  |

### 0x302 CaptureRelease
Main → Camera / DLC 8 / イベント
Uses a current Camera event lease. Release requires verified saved ACK or separately authorized discard policy.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| LeaseToken | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  |  |
| CaptureId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  | Nonzero ID; no wrap within session. |
| Reserved | 48 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  |  |

### 0x310 CaptureResult
Camera → Main / DLC 8 / イベント
Application state by capture ID; repeat state idempotently.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| CaptureId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  | Nonzero ID; no wrap within session. |
| State | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| ErrorCode | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |

State: 0=Pending, 1=Accepted, 2=Running, 3=Acquired, 4=Held, 5=Transferred, 6=Complete, 7=Failed

ErrorCode: 0=None, 1=NotImplemented, 2=SensorTimeout, 3=GnssInvalid, 4=AttitudeInvalid, 5=EncoderFault, 6=MotorStall, 7=Overcurrent, 8=DeploymentFailed, 9=CaptureFailed, 10=StereoPairInvalid, 11=BufferFull, 12=CanTimeout, 13=WifiDisconnected, 14=StaleCommand, 15=ProtocolMismatch, 16=UnexpectedReboot, 17=InvalidConfiguration, 18=ClockReset, 19=InvalidCommand, 20=Cancelled, 255=Unknown

### 0x311 CameraStatus
Camera → Main / DLC 8 / 200 ms
Periodic camera observation.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| SampleSequence | 32 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| FreeSlots | 40 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | 255 unavailable. |
| Flags | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | b0 ready b1 wifi_connected b2 wifi_valid b3 buffer_full b4-b7 reserved. |
| ErrorCode | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |

ErrorCode: 0=None, 1=NotImplemented, 2=SensorTimeout, 3=GnssInvalid, 4=AttitudeInvalid, 5=EncoderFault, 6=MotorStall, 7=Overcurrent, 8=DeploymentFailed, 9=CaptureFailed, 10=StereoPairInvalid, 11=BufferFull, 12=CanTimeout, 13=WifiDisconnected, 14=StaleCommand, 15=ProtocolMismatch, 16=UnexpectedReboot, 17=InvalidConfiguration, 18=ClockReset, 19=InvalidCommand, 20=Cancelled, 255=Unknown

### 0x320 ImageTransferStatus
Camera → Main / DLC 8 / イベント
Transfer/verified ground receipt details; never inferred from CAN ACK.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| CaptureId | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  | Nonzero ID; no wrap within session. |
| Flags | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | b0 left sent b1 right sent b2 left saved ACK b3 right saved ACK b4-b7 reserved. |
| ErrorCode | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |

ErrorCode: 0=None, 1=NotImplemented, 2=SensorTimeout, 3=GnssInvalid, 4=AttitudeInvalid, 5=EncoderFault, 6=MotorStall, 7=Overcurrent, 8=DeploymentFailed, 9=CaptureFailed, 10=StereoPairInvalid, 11=BufferFull, 12=CanTimeout, 13=WifiDisconnected, 14=StaleCommand, 15=ProtocolMismatch, 16=UnexpectedReboot, 17=InvalidConfiguration, 18=ClockReset, 19=InvalidCommand, 20=Cancelled, 255=Unknown

### 0x410 DrivePowerStatus
Drive → Main / DLC 8 / 500 ms
Optional diagnostic. Unavailable fields use sentinel; not independent protection.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| Voltage | 32 | 16 | unsigned | 0.001 / 0 | 0 ～ 65.535 | V | Raw 65535 unavailable. |
| Current | 48 | 16 | signed | 0.001 / 0 | -32.768 ～ 32.767 | A | Raw -32768 unavailable. |

### 0x420 CameraPowerStatus
Camera → Main / DLC 8 / 500 ms
Optional diagnostic. Unavailable fields use sentinel; not independent protection.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| SessionTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  | Receiver-issued session tag; zero is invalid. |
| Voltage | 32 | 16 | unsigned | 0.001 / 0 | 0 ～ 65.535 | V | Raw 65535 unavailable. |
| Current | 48 | 16 | signed | 0.001 / 0 | -32.768 ～ 32.767 | A | Raw -32768 unavailable. |

### 0x701 MainHeartbeat
Main → Drive, Camera / DLC 8 / 200 ms
Observational only. Never extends motion lease.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| BootTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  |  |
| Sequence | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  |  |
| ProtocolVersion | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| HealthFlags | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | b0 ready b1 fault b2 emergency_latched b3-b7 reserved. |

### 0x702 DriveHeartbeat
Drive → Main, Camera / DLC 8 / 200 ms
Observational only. Never extends motion lease.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| BootTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  |  |
| Sequence | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  |  |
| ProtocolVersion | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| HealthFlags | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | b0 ready b1 fault b2 emergency_latched b3-b7 reserved. |

### 0x703 CameraHeartbeat
Camera → Main, Drive / DLC 8 / 200 ms
Observational only. Never extends motion lease.

| Signal | Start bit | Length | Type | Scale / offset | Range | Unit | Note |
|---|---:|---:|---|---|---|---|---|
| BootTag | 0 | 32 | unsigned | 1 / 0 | 0 ～ 4294967295 |  |  |
| Sequence | 32 | 16 | unsigned | 1 / 0 | 0 ～ 65535 |  |  |
| ProtocolVersion | 48 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  |  |
| HealthFlags | 56 | 8 | unsigned | 1 / 0 | 0 ～ 255 |  | b0 ready b1 fault b2 emergency_latched b3-b7 reserved. |
