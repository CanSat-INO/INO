# INØ STEP 12 CAN draft 0.1

This is a 30-message design-discussion draft. Classic CAN, standard 11-bit identifiers, DLC 8, Intel little endian and 500 kbit/s are provisional. STEP 13 is not agreed, and the DBC and generated codec are **not approved for hardware actuation**.

- `ino_can_draft.dbc` and `MESSAGE_LAYOUT.md`: supplied draft frame layout and behavior notes.
- `test_vectors.json` and `check_dbc.py`: original golden vector and strict cantools check.
- `verify_draft.py` and `codec_smoke.c`: supplemental offline checks.
- [STEP 13 proposal](STEP13_PROPOSAL.md): open decisions and SDK compatibility; no production protocol is established.
- [Verification](VERIFICATION.md): pinned dependency, reproducible commands, coverage and limits.

Main, Camera, Drive and the team lead must agree on changes before adopting a CAN specification. Link-layer ACK is distinct from application acceptance and completion. Loss, expiry, reboot, duplicate events and recovery must be addressed before hardware use. The earlier joint-design table, bit rate and version were TBD; the draft values above are proposals, not an approval.
