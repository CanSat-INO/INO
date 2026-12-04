# Requires cantools. Run only offline; does not transmit CAN.
from pathlib import Path
import json
import cantools
p=Path(__file__).resolve().parent
db=cantools.database.load_file(p/'ino_can_draft.dbc', strict=True)
assert len(db.messages)==30
assert len({m.frame_id for m in db.messages})==len(db.messages)
for m in db.messages:
    assert not m.is_extended_frame and m.length==8 and m.frame_id<=0x7ff
for v in json.loads((p/'test_vectors.json').read_text()):
    data=db.encode_message(v['message'],v['signals'],strict=True)
    assert data.hex().upper()==v['hex'],data.hex()
    decoded=db.decode_message(v['message'],data,decode_choices=False)
    assert all(abs(decoded[k]-x)<1e-9 for k,x in v['signals'].items())
print('DBC parse and golden vector PASS')
