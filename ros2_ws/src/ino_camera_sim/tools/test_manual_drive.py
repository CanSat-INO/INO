import json

from manual_drive import LEASE_NS, command


def test_lease_expiry_and_invalid_input_fail_closed(tmp_path):
    lease = tmp_path / "manual-lease.json"
    assert command(lease, 5) == (0., 0.)
    lease.write_text(json.dumps({"at_ns": 5, "direction": "forward"}))
    assert command(lease, 5 + LEASE_NS - 1) == (.04, 0.)
    assert command(lease, 5 + LEASE_NS) == (0., 0.)
    assert command(lease, 4) == (0., 0.)
    lease.write_text(json.dumps({"at_ns": 5, "direction": None}))
    assert command(lease, 5) == (0., 0.)
    lease.write_text("{")
    assert command(lease, 5) == (0., 0.)
