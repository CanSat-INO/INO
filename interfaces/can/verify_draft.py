"""Offline draft layout checks; this is not a protocol safety implementation."""
from pathlib import Path
import cantools

p = Path(__file__).resolve().parent
db = cantools.database.load_file(p / 'ino_can_draft.dbc', strict=True)
assert len(db.messages) == 30
assert len({m.frame_id for m in db.messages}) == 30
for m in db.messages:
    assert not m.is_extended_frame and not m.is_fd and m.frame_id <= 0x7ff and m.length == 8
    bits = set()
    for s in m.signals:
        assert s.byte_order == 'little_endian'
        positions = set(range(s.start, s.start + s.length))
        assert not bits.intersection(positions) and max(positions) < 64
        bits.update(positions)
        if s.choices:
            assert all(0 <= k < 2**s.length for k in s.choices)
    assert bits == set(range(64)), m.name

vectors = [
    ({'LinearVelocity': -2.047, 'AngularVelocity': -10.235, 'Sequence': 1, 'LeaseToken': 1}, '0118800101000000'),
    ({'LinearVelocity': 2.047, 'AngularVelocity': 10.235, 'Sequence': 255, 'LeaseToken': 4294967295}, 'FFF77FFFFFFFffff'),
    ({'LinearVelocity': 0, 'AngularVelocity': 0, 'Sequence': 1, 'LeaseToken': 1}, '0000000101000000'),
]
for signals, expected in vectors:
    data = db.encode_message('DriveCommand', signals, strict=True)
    assert data.hex().lower() == expected.lower(), (data.hex(), expected)
    decoded = db.decode_message('DriveCommand', data, decode_choices=False)
    assert all(abs(decoded[k] - v) < 1e-9 for k, v in signals.items())
for field, value in [('LinearVelocity', -2.048), ('AngularVelocity', -10.24), ('Sequence', 0), ('LeaseToken', 0)]:
    signals = dict(vectors[2][0]); signals[field] = value
    try:
        db.encode_message('DriveCommand', signals, strict=True)
    except (cantools.database.errors.EncodeError, OverflowError):
        pass
    else:
        raise AssertionError(f'accepted invalid {field}={value}')
try:
    db.decode_message('DriveCommand', bytes(7))
except cantools.database.errors.DecodeError:
    pass
else:
    raise AssertionError('short frame accepted')
# Decode intentionally reveals prohibited raw -2048: the caller must reject it.
assert db.decode_message('DriveCommand', bytes.fromhex('0008000101000000'), decode_choices=False)['LinearVelocity'] == -2.048
print('offline structure, enum metadata, boundaries and malformed frame PASS')
