# INØ STEP 12 DBC draft 0.1

- 30 messages; draft only, not approved for hardware.
- `ino_can_draft.dbc`: frame layout; `MESSAGE_LAYOUT.md`: complete signal list and pending behavior; `test_vectors.json`: independent golden vector; `check_dbc.py`: optional cantools parser check.
- Local structural check: IDs unique/standard, all fields fill 64 bits without overlap, golden vector arithmetic checked. cantools unavailable in creation environment; parse/code generation NOT run.
- On development PC: `python -m pip install cantools`, then `python check_dbc.py`. After STEP 13 and approval: `python -m cantools generate_c_source ino_can_draft.dbc`. Do not use generated codec to actuate hardware before protocol/safety review.
- No GitHub changes.

## Integration and verification status

The five draft 0.1 files above are preserved as supplied. See [STEP 13 proposal](STEP13_PROPOSAL.md) for unresolved behavior and SDK compatibility. This proposal is not an agreed interface or authorization to drive hardware. `cantools` strict parsing checks layout, not all semantic restrictions. Generated codec output is experimental and **not approved for hardware actuation**. Offline verification instructions and limitations: [verification](VERIFICATION.md).

## 既存の共同設計の前提

Main・Camera・Driveで、Heartbeat・状態・走行指令の周期通知と撮影・展開・結果・異常イベントを設計する。バスACKとアプリの受付・実行・完了・失敗を区別する。重複、失効、再起動、途絶と復旧を試験する。従来の表の ID、DLC、型、周期、期限、結果、異常は TBD。ビットレート・バージョンは未合意であり、上記 500 kbps は暫定案。
