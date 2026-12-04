import json
import unittest
from sim import Simulation, run

CONNECT = dict(op='connect', mission=10, peer_mission=10, main_boot=5, drive_boot=1, version=1, peer_version=1, tag=7)
EVIDENCE = dict(op='evidence', released=True, landed=True)
CMD = dict(LinearVelocity=0.06, AngularVelocity=-0.2, Sequence=1, LeaseToken=42)

def send(name, signals, **kw): return dict(op='send', message=name, signals=signals, **kw)

def setup():
    sim = Simulation(123)
    for a in (CONNECT, EVIDENCE, dict(op='arm'), dict(op='lease', token=42, lifetime_ms=100)):
        sim.apply(a)
    return sim

def events(sim, name): return sum(item['event'] == name for item in sim.log)

class OfflineTests(unittest.TestCase):
    def test_mismatch_and_interlocks(self):
        s = Simulation(1)
        s.apply(dict(CONNECT, peer_version=2)); s.apply(EVIDENCE); s.apply(dict(op='arm'))
        self.assertIsNone(s.session); self.assertFalse(s.armed)
        s.apply(dict(CONNECT, peer_mission=11)); self.assertIsNone(s.session)
        s.apply(CONNECT); s.apply(dict(op='evidence', released=True, landed=False)); s.apply(dict(op='arm'))
        self.assertFalse(s.armed)

    def test_loss_duplicate_delay_and_expiry(self):
        s = setup()
        s.apply(send('DriveCommand', CMD, drop=True)); s.apply(dict(op='advance', ms=0))
        self.assertEqual(events(s, 'command_accepted'), 0)
        s.apply(send('DriveCommand', CMD, duplicates=1)); s.apply(dict(op='advance', ms=0))
        self.assertEqual(events(s, 'command_accepted'), 1)
        self.assertEqual(events(s, 'command_rejected'), 1)
        s.apply(send('DriveCommand', dict(CMD, Sequence=2), delay_ms=100)); s.apply(dict(op='advance', ms=100))
        self.assertEqual(events(s, 'command_accepted'), 1)
        self.assertEqual(events(s, 'command_rejected'), 2)

    def test_reboot_stale_token_and_session(self):
        s = setup(); s.apply(send('DriveCommand', CMD, delay_ms=10)); s.apply(dict(op='reboot'))
        s.apply(CONNECT); self.assertIsNone(s.session)
        s.apply(dict(CONNECT, drive_boot=2, tag=8)); s.apply(EVIDENCE); s.apply(dict(op='arm'))
        s.apply(dict(op='lease', token=42, lifetime_ms=100)); self.assertEqual(events(s, 'lease_rejected'), 1)
        s.apply(dict(op='advance', ms=10)); self.assertEqual(events(s, 'command_rejected'), 1)

    def test_deploy_once_and_reboot(self):
        s = setup(); s.apply(dict(op='permit', token=55, request=4, lifetime_ms=50))
        frame = send('DeployCommand', dict(PermitToken=55, RequestId=4, Reserved=0), duplicates=1)
        s.apply(frame); s.apply(dict(op='advance', ms=0))
        self.assertEqual(s.effect_count, 1); self.assertEqual(events(s, 'deploy_rejected'), 1)
        s.apply(dict(op='reboot')); s.apply(frame); s.apply(dict(op='advance', ms=0))
        self.assertEqual(s.effect_count, 1)

    def test_stop_and_explicit_recovery(self):
        s = setup()
        s.apply(send('EmergencyStop', dict(SessionTag=0, StopEventId=1, Reason=2, Reserved=0)))
        s.apply(dict(op='advance', ms=0)); s.apply(dict(op='arm'))
        self.assertTrue(s.estop); self.assertFalse(s.armed)
        s.apply(dict(op='reboot')); s.apply(dict(op='reset_estop', operator_reset=True))
        self.assertTrue(s.estop)
        s.apply(EVIDENCE); s.apply(dict(op='reset_estop', operator_reset=True))
        self.assertFalse(s.estop); self.assertIsNone(s.session); self.assertFalse(s.armed)

    def test_replay_log_determinism(self):
        scenario = {'seed': 99, 'actions': [CONNECT, EVIDENCE, {'op': 'arm'}, {'op': 'lease', 'token': 42, 'lifetime_ms': 100}, send('DriveCommand', CMD), {'op': 'advance', 'ms': 0}]}
        self.assertEqual(json.dumps(run(scenario)), json.dumps(run(scenario)))
        self.assertEqual(run(scenario)['input'], scenario)
        self.assertEqual(next(e['hex'] for e in run(scenario)['events'] if e['event'] == 'frame_received'), '3c80fd0178563412'.replace('78563412', '2a000000'))

if __name__ == '__main__': unittest.main()

