"""Deterministic STEP 13 thought experiment. No hardware I/O or production authority."""
import argparse
import heapq
import json
import random
from pathlib import Path
import cantools

DB = cantools.database.load_file(Path(__file__).resolve().parents[1] / 'ino_can_draft.dbc', strict=True)

class Simulation:
    def __init__(self, seed):
        self.now = 0
        self.rng = random.Random(seed)
        self.seed = seed
        self.queue = []
        self.order = 0
        self.log = []
        self.boot = 1
        self.session = None
        self.lease = None
        self.issued = set()
        self.sequence = 0
        self.estop = False
        self.released = False
        self.landed = False
        self.armed = False
        self.deployed = False
        self.events = {}
        self.permits = {}
        self.effect_count = 0

    def record(self, event, **details):
        self.log.append(dict(time_ms=self.now, event=event, **details))

    def invalidate(self):
        self.session = None
        self.lease = None
        self.armed = False
        self.sequence = 0
        self.permits.clear()

    def apply(self, action):
        kind = action['op']
        if kind == 'advance':
            target = self.now + action['ms']
            if target < self.now:
                raise ValueError('virtual clock cannot move backwards')
            while self.queue and self.queue[0][0] <= target:
                when, _, name, data = heapq.heappop(self.queue)
                self.now = when
                self.receive(name, data)
            self.now = target
            if self.lease and self.now >= self.lease[1]:
                self.armed = False
            self.record('advance')
        elif kind == 'connect':
            self.invalidate()
            match = (action['mission'] == action['peer_mission'] and action['version'] == action['peer_version'] and action['drive_boot'] == self.boot and action['main_boot'] > 0 and action['mission'] > 0 and action['version'] > 0 and action['tag'] > 0)
            if match:
                self.session = (action['mission'], action['main_boot'], self.boot, action['version'], action['tag'])
            self.record('connected' if match else 'session_mismatch')
        elif kind == 'evidence':
            self.released, self.landed = action['released'], action['landed']
            self.record('evidence')
        elif kind == 'arm':
            self.armed = bool(self.session and self.released and self.landed and not self.estop)
            self.record('arm_accepted' if self.armed else 'arm_rejected')
        elif kind == 'lease':
            token = action['token']
            if not self.armed or token <= 0 or token in self.issued or action['lifetime_ms'] <= 0:
                self.record('lease_rejected'); return
            self.issued.add(token)
            self.lease = (token, self.now + action['lifetime_ms'], self.session)
            self.sequence = 0
            self.record('lease_issued', token=token, expires=self.lease[1])
        elif kind == 'send':
            name = action['message']
            data = DB.encode_message(name, action['signals'], strict=True)
            if action.get('drop', False):
                self.record('dropped', message=name, hex=data.hex()); return
            delay = action.get('delay_ms', 0)
            if delay < 0: raise ValueError('negative delay')
            for _ in range(1 + action.get('duplicates', 0)):
                self.order += 1
                heapq.heappush(self.queue, (self.now + delay, self.order, name, data))
            self.record('queued', message=name, hex=data.hex())
        elif kind == 'reboot':
            self.boot += 1
            self.invalidate()
            self.released = self.landed = False
            self.record('reboot')
        elif kind == 'reset_estop':
            # Proposal only: explicit recovery plus renewed physical evidence.
            if action.get('operator_reset') and self.released and self.landed:
                self.estop = False
                self.invalidate()
                self.record('estop_reset')
            else: self.record('reset_rejected')
        elif kind == 'permit':
            token, request = action['token'], action['request']
            if self.session and self.released and self.landed and not self.estop and not self.deployed and token > 0 and token not in self.issued and request > 0 and action['lifetime_ms'] > 0:
                self.issued.add(token)
                self.permits[token] = (request, self.session, self.now + action['lifetime_ms'])
                self.record('permit_issued', token=token)
            else: self.record('permit_rejected')
        else:
            raise ValueError('unknown operation: ' + kind)

    def receive(self, name, data):
        s = DB.decode_message(name, data, decode_choices=False)
        self.record('frame_received', message=name, hex=data.hex(), signals=s)
        if name in ('EmergencyStop', 'DriveStop'):
            self.armed = False; self.lease = None
            if name == 'EmergencyStop': self.estop = True
            self.record('stopped'); return
        if name == 'DriveCommand':
            valid = (self.armed and not self.estop and self.session and self.lease and self.lease[2] == self.session and s['LeaseToken'] == self.lease[0] and self.now < self.lease[1] and self.sequence < s['Sequence'] <= 255 and -2.047 <= s['LinearVelocity'] <= 2.047 and -10.235 <= s['AngularVelocity'] <= 10.235)
            if valid:
                self.sequence = s['Sequence']
                self.record('command_accepted', sequence=self.sequence)
            else: self.record('command_rejected')
        elif name == 'DeployCommand':
            token, request = s['PermitToken'], s['RequestId']
            permit = self.permits.pop(token, None)
            valid = (permit and permit[0] == request and permit[1] == self.session and self.now < permit[2] and s['Reserved'] == 0 and self.released and self.landed and not self.estop and not self.deployed)
            if valid:
                self.deployed = True
                self.effect_count += 1
                self.events[(self.session, request)] = 'complete'
                self.record('deploy_effect')
            else: self.record('deploy_rejected')
        else:
            self.record('unsupported_frame')

def run(scenario):
    sim = Simulation(scenario['seed'])
    for action in scenario['actions']:
        sim.apply(action)
    return {'seed': scenario['seed'], 'input': scenario, 'events': sim.log, 'pending': len(sim.queue)}

def main():
    parser = argparse.ArgumentParser(description='Offline experimental CAN simulation; never transmits')
    parser.add_argument('scenario', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    result = run(json.loads(args.scenario.read_text(encoding='utf-8')))
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

if __name__ == '__main__': main()
