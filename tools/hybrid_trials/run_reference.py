"""Run a bounded standard-field hybrid demonstration and retain its evidence."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import yaml

ROOT = Path(__file__).resolve().parents[2]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--wall-timeout', type=float, default=240.)
    p.add_argument('--gui', action='store_true')
    p.add_argument('--height-m', type=float, default=.5)
    p.add_argument('--lift-duration-s', type=float, default=3.)
    p.add_argument('--wind-east-mps', type=float, default=0.)
    p.add_argument('--wind-north-mps', type=float, default=0.)
    p.add_argument('--seed', type=int, default=27)
    p.add_argument('--goal-east-m', type=float, default=.25)
    p.add_argument('--goal-north-m', type=float, default=0.)
    a = p.parse_args()
    import math
    if (not all(math.isfinite(v) for v in (a.wall_timeout, a.height_m, a.lift_duration_s, a.wind_east_mps, a.wind_north_mps, a.goal_east_m, a.goal_north_m)) or not .1 <= a.height_m <= 200 or not .1 <= a.lift_duration_s <= 120 or abs(a.wind_east_mps) > 30 or abs(a.wind_north_mps) > 30 or not 0 <= a.seed < 2**64 or not .13 <= a.goal_east_m <= 2 or a.goal_north_m != 0):
        p.error('invalid scenario parameters')
    if a.wall_timeout <= 0:
        p.error('wall-timeout must be positive')
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / 'ground').mkdir()
    # Illustrative only; these are not hardware specifications or acceptance criteria.
    spec = {'modes': {'main': 'external', 'camera': 'mock', 'drive': 'mock',
                      'vision': 'disabled', 'station': 'mock'},
            'bench_fault': 'none', 'start_phase': 'power-on', 'world': 'ground_navigation',
            'field': 'standard', 'height_m': a.height_m, 'lift_duration_s': a.lift_duration_s,
            'wind_east_mps': a.wind_east_mps, 'wind_north_mps': a.wind_north_mps, 'faults': {}, 'seed': a.seed,
            'goal_enu_m': [a.goal_east_m, a.goal_north_m, 0.], 'goal_tolerance_m': .13}
    (out / 'spec.json').write_text(json.dumps(spec, indent=2) + '\n')
    cfg = yaml.safe_load((ROOT / 'ros2_ws/src/ino_mission_sim/config/ground_navigation.yaml').read_text())
    robot = cfg['robot']
    binary = out / 'controller'
    header = ROOT / 'tools/hybrid_trials/controllers/reference_main.hpp'
    build = ['g++', '-std=c++17', '-O1', '-I' + str(ROOT / 'interfaces/include'),
             '-I' + str(ROOT / 'cansat/development/include'),
             '-DINO_TRIAL_CONTROLLER_HEADER="' + str(header) + '"',
             str(ROOT / 'examples/module_adapters/resident.cpp'),
             str(ROOT / 'cansat/development/src/DriveScaffold.cpp'),
             str(ROOT / 'cansat/development/src/CameraScaffold.cpp'), '-o', str(binary)]
    with (out / 'build.log').open('w') as f:
        subprocess.run(build, stdout=f, stderr=subprocess.STDOUT, check=True)
    cmds = [
        ('gazebo', ['ros2', 'launch', str(ROOT / 'ros2_ws/src/ino_mission_sim/launch/ground.launch.py'),
                    'gui:=' + str(a.gui).lower(), 'rviz:=false', 'sensors_only:=true', 'drive:=true',
                    'bench:=none', 'runtime:=' + str(out / 'ground')]),
        ('bench', [sys.executable, str(ROOT / 'tools/hybrid_trials/node.py'), str(out / 'spec.json'),
                   str(out), str(robot['track_separation_m']), str(robot['track_height_m']/2)]),
        ('resident', [sys.executable, str(ROOT / 'examples/module_adapters/resident.py'),
                      'main', str(binary), 'hybrid']),
    ]
    processes, logs = [], []
    terminal = None
    def request_stop(_signum, _frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, request_stop)
    try:
        for name, command in cmds:
            log = (out / (name + '.log')).open('w'); logs.append(log)
            processes.append((name, subprocess.Popen(command, cwd=ROOT, stdout=log,
                                                       stderr=subprocess.STDOUT, start_new_session=True)))
        end = time.monotonic() + a.wall_timeout
        cursor = 0
        main_seen = False
        while time.monotonic() < end:
            events = out / 'module-events.jsonl'
            if events.exists():
                with events.open() as f:
                    f.seek(cursor)
                    while True:
                        line = f.readline()
                        if not line:
                            break
                        if not line.endswith('\n'):
                            break
                        try: event = json.loads(line)
                        except ValueError: break
                        cursor = f.tell()
                        if event.get('kind') == 'hybrid_terminal': terminal = event
                        if event.get('kind') == 'main_state': main_seen = True
            if terminal:
                break
            for name, proc in processes:
                if proc.poll() is not None:
                    terminal = {'status': 'failed', 'reason': f'{name} exited ({proc.returncode}); see {name}.log'}
                    break
            if terminal:
                break
            time.sleep(.1)
    except KeyboardInterrupt:
        terminal = {'status': 'cancelled', 'reason': 'interrupted'}
    finally:
        for _, proc in reversed(processes):
            if proc.poll() is None:
                try: os.killpg(proc.pid, signal.SIGINT)
                except ProcessLookupError: pass
        for _, proc in reversed(processes):
            try: proc.wait(timeout=12)
            except subprocess.TimeoutExpired:
                try: os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError: pass
                try: proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    try: os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError: pass
                    proc.wait()
        for log in logs: log.close()
    if terminal is None:
        blocked = ('mission did not finish' if (out / 'mission-truth.jsonl').stat().st_size
                   else 'waiting for Gazebo clock and Main readiness') if (out / 'mission-truth.jsonl').exists() else 'waiting for bench startup'
        if not main_seen:
            blocked += '; no Main state received'
        terminal = {'status': 'failed', 'reason': f'wall timeout: {blocked}; see bench.log, gazebo.log and resident.log'}
    (out / 'result.json').write_text(json.dumps(terminal, indent=2) + '\n')
    print(json.dumps(terminal), flush=True)
    return 0 if terminal.get('status') == 'completed' else 1


if __name__ == '__main__': sys.exit(main())
