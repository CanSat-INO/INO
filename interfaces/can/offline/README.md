# Experimental offline STEP 13 model

This is a proposal-testing toy model, **not an agreed protocol, production implementation, safety gate, or hardware-approved codec**. It uses only in-memory frames and cannot open or transmit to CAN devices. It does not depend on ROS, Gazebo or SocketCAN. Python and the pinned cantools dependency in `../requirements.txt` run on Windows, macOS and Linux.

From `interfaces/can`:

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s offline -p 'test_*.py' -v
python offline/sim.py offline/example.json --output result.json
```

The JSON input contains a seed and ordered operations; the output contains the seed, complete input and deterministic timestamped events including encoded and decoded DBC bytes. The seed is reserved for reproducible future fault generation; current faults are explicitly prescribed, not random. Virtual time only moves with `advance`. Frames can be dropped, delayed or duplicated. Exact expiry rejects a command; duplicate sequence and old token are rejected. Example values and timing are test inputs, not recommended settings.

Limitations: session negotiation, physical evidence, lease and permit issuance are simplified direct model operations, not specified CAN frames or real clocks; the model does not establish identities, authenticate devices, protect persistent storage or prove unique tokens across actual processes/power loss. Event storage and physical state are in memory. A simulated reboot preserves only the model's issued-token history, deployment state and emergency latch, which assumes durable knowledge unavailable to a real reboot. Repeated deployment is rejected, rather than returning a cached application result. Queue bounds, timeout and token overlap policies, malformed frames and other message types are incomplete. Unknown physical state after actual restart must remain unsafe. The supplied model cannot demonstrate hardware safety or replace team agreement and physical testing.

担当者向けの日本語の読み方、メッセージ一覧、OS 別実行手順、配布向け CLI 契約、未合意事項は [TEAM_GUIDE_JA.md](../TEAM_GUIDE_JA.md) を参照。
