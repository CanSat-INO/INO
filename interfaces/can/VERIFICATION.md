# Offline verification

From this directory, install the pinned dependency with `python -m pip install -r requirements.txt` in a virtual environment and run `python check_dbc.py` and `python verify_draft.py`. The latter checks strict parsing, bit coverage, range boundaries, raw reserved values, enum metadata, malformed payloads, and selected independent vectors. Semantic rules are not enforced by the DBC library. `python -m cantools generate_c_source --output-directory <temporary-dir> ino_can_draft.dbc` generates experimental codec only; generated packing functions do not implement the session, safety or validation state machine. Never connect this codec to hardware.

The original supplied golden vector remains in test_vectors.json; supplemental vectors and checks live in verify_draft.py. Session behavior is proposed and not implemented or verified. No SocketCAN or device is required.

With a C compiler and C++ compiler, run the smoke test against the generated temporary files (replace `<temporary-dir>`):

```sh
cc -std=c11 -Wall -Wextra -Werror -I<temporary-dir> codec_smoke.c <temporary-dir>/ino_can_draft.c -o <temporary-dir>/smoke
<temporary-dir>/smoke
c++ -std=c++17 -Wall -Wextra -Werror -I<temporary-dir> -x c++ codec_smoke.c <temporary-dir>/ino_can_draft.c -o <temporary-dir>/smoke-cpp
<temporary-dir>/smoke-cpp
```

This exercises the supplied DriveCommand vector and truncated input, not every message or semantic rule. Loss, delay, duplicate, stale lease and reboot scenarios remain unimplemented and unverified.

