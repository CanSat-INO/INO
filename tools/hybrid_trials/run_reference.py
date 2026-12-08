"""Run a bounded standard-field hybrid demonstration and retain its evidence."""
import argparse
import json
import os
from pathlib import Path
import signal
import csv
from hashlib import sha256
import subprocess
import sys
import time
from collections import Counter
from statistics import median

ROOT = Path(__file__).resolve().parents[2]


def write_timing_summary(out, gui):
    def read_jsonl(name):
        path = out / name
        if not path.is_file():
            return []
        with path.open() as stream:
            return [json.loads(line) for line in stream if line.endswith('\n')]

    def intervals(values):
        return [(b - a) / 1e6 for a, b in zip(values, values[1:])]

    def summary(values):
        return {'samples': len(values), 'median_ms': median(values) if values else None,
                'max_ms': max(values) if values else None}

    events = read_jsonl('module-events.jsonl')
    resident = read_jsonl('resident-timing.jsonl')
    truth = read_jsonl('mission-truth.jsonl')
    clock_rows = [row for row in resident if row['event'] == 'clock']
    clock_ratio = None
    if len(clock_rows) >= 2:
        first, last = clock_rows[0], clock_rows[-1]
        duration = last['wall_ns'] - first['wall_ns']
        if duration > 0:
            clock_ratio = (last['sim_ns'] - first['sim_ns']) / duration
    last_truth = truth[-1] if truth else {}
    bench_clock_path = out / 'bench-clock.csv'
    bench_clock = []
    if bench_clock_path.is_file():
        with bench_clock_path.open() as stream:
            bench_clock = [int(row['wall_monotonic_ns']) for row in csv.DictReader(stream)]
    startup = next((row for row in resident if row['event'] == 'startup'), {})
    last_main_state = next((row.get('state') for row in reversed(events) if row.get('kind') == 'main_state'), None)
    last_main_output = next((row for row in reversed(resident) if row['event'] == 'main_output'), {})
    report = {
        'gui': gui,
        'ros': {key: os.environ.get(key) for key in ('ROS_DISTRO', 'ROS_DOMAIN_ID', 'RMW_IMPLEMENTATION', 'GZ_PARTITION')},
        'middleware': startup.get('middleware'),
        'sim_to_wall_ratio_observed': clock_ratio,
        'bench_clock_receive_interval': summary(intervals(bench_clock)),
        'clock_source_interval': summary(intervals([row['source_ns'] for row in clock_rows if row.get('source_ns')])),
        'clock_sim_stamp_interval': summary(intervals([row['sim_ns'] for row in clock_rows])),
        'resident_clock_receive_interval': summary(intervals([row['wall_ns'] for row in clock_rows])),
        'bench_send_interval': summary(intervals([row['bench_sent_ns'] for row in events if row['kind'] == 'sensors'])),
        'resident_bench_receive_interval': summary(intervals([row['wall_ns'] for row in resident if row['event'] == 'bench_receive'])),
        'resident_bench_accepted': sum(row['event'] == 'bench_accepted' for row in resident),
        'worker_response_including_poll': summary([row['round_trip_ns'] / 1e6 for row in resident
                                                   if row['event'] == 'worker_reply' and row['request'] == 'sensors']),
        'invalidations': Counter(row['reason'] for row in resident if row['event'] in ('invalidated', 'bench_rejected')),
        'last_main_state_at_resident': last_main_output.get('state'),
        'last_main_state_at_bench': last_main_state,
        'last_handoff': last_truth.get('handoff'),
        'last_motion_ready': last_truth.get('motion_ready'),
        'drive_admitted': last_truth.get('drive_admitted'),
    }
    (out / 'timing-summary.json').write_text(json.dumps(report, indent=2) + '\n')


def build_controller(controller, out, root=ROOT):
    adapter = root / 'examples/module_adapters/resident.cpp'
    sdk = root / 'cansat/development'
    main_source = sdk / 'src/MainScaffold.cpp'
    if controller not in ('reference', 'sdk'):
        raise ValueError(f'unknown Main controller: {controller}')
    if controller == 'sdk' and not main_source.is_file():
        raise ValueError(f'cannot find SDK Main source: {main_source}')
    sources = [adapter, *sorted(source for source in (sdk / 'src').glob('*.cpp')
                                if controller == 'sdk' or source != main_source)]
    flags = []
    if controller == 'reference':
        header = root / 'tools/hybrid_trials/controllers/reference_main.hpp'
        flags.append('-DINO_TRIAL_CONTROLLER_HEADER=' + json.dumps(str(header), ensure_ascii=False))

    binary = out / 'controller'
    command = ['g++', '-std=c++17', '-O1', '-I' + str(root / 'interfaces/include'),
               '-I' + str(sdk / 'include'), *flags, *map(str, sources), '-o', str(binary)]
    paths = [*sources, *(sdk / 'include').glob('*.h'), *(root / 'interfaces/include').rglob('*.hpp'),
             root / 'tools/sim_trials/controllers/numerical_main.hpp']
    if controller == 'reference':
        paths.append(header)

    def source_hashes():
        return {str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}

    def git(*args):
        result = subprocess.run(['git', *args], cwd=root, capture_output=True, text=True, check=False)
        return result.stdout.strip() if result.returncode == 0 else None

    commit = git('rev-parse', 'HEAD')
    status = git('status', '--porcelain')
    record = {'controller': controller, 'commit': commit,
              'worktree_dirty': bool(status) if status is not None else None,
              'source_sha256': source_hashes(), 'command': command}
    provenance = out / 'controller-build.json'
    provenance.write_text(json.dumps(record, indent=2) + '\n')
    with (out / 'build.log').open('w') as log:
        subprocess.run(['g++', '--version'], stdout=log, stderr=subprocess.STDOUT, check=True)
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=90)
    if record['source_sha256'] != source_hashes() or commit != git('rev-parse', 'HEAD'):
        raise ValueError('Controller source or revision changed during build')
    record['binary_sha256'] = sha256(binary.read_bytes()).hexdigest()
    provenance.write_text(json.dumps(record, indent=2) + '\n')
    return binary


def main():
    import yaml

    p = argparse.ArgumentParser()
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--wall-timeout', type=float, default=240.)
    p.add_argument('--gui', action='store_true')
    p.add_argument('--controller', choices=('reference', 'sdk'), default='reference')
    for role in ('drive', 'camera'):
        p.add_argument('--' + role, choices=('mock', 'external'), default='mock')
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
    spec = {'modes': {'main': 'external', 'camera': a.camera, 'drive': a.drive,
                      'vision': 'disabled', 'station': 'mock'},
            'controller': a.controller, 'bench_fault': 'none', 'start_phase': 'power-on', 'world': 'ground_navigation',
            'field': 'standard', 'height_m': a.height_m, 'lift_duration_s': a.lift_duration_s,
            'wind_east_mps': a.wind_east_mps, 'wind_north_mps': a.wind_north_mps, 'faults': {}, 'seed': a.seed,
            'goal_enu_m': [a.goal_east_m, a.goal_north_m, 0.], 'goal_tolerance_m': .13}
    (out / 'spec.json').write_text(json.dumps(spec, indent=2) + '\n')
    cfg = yaml.safe_load((ROOT / 'ros2_ws/src/ino_mission_sim/config/ground_navigation.yaml').read_text())
    robot = cfg['robot']
    try:
        binary = build_controller(a.controller, out)
    except (subprocess.SubprocessError, OSError, ValueError) as error:
        terminal = {'status': 'failed', 'reason': f'Main build failed: {error}; see build.log'}
        (out / 'result.json').write_text(json.dumps(terminal, indent=2) + '\n')
        return 1
    cmds = [
        ('gazebo', ['ros2', 'launch', str(ROOT / 'ros2_ws/src/ino_mission_sim/launch/ground.launch.py'),
                    'gui:=' + str(a.gui).lower(), 'rviz:=false', 'sensors_only:=true', 'drive:=true',
                    'bench:=none', 'runtime:=' + str(out / 'ground')]),
        ('bench', [sys.executable, str(ROOT / 'tools/hybrid_trials/node.py'), str(out / 'spec.json'),
                   str(out), str(robot['track_separation_m']), str(robot['track_height_m']/2)]),
        ('resident', [sys.executable, str(ROOT / 'examples/module_adapters/resident.py'),
                      'main', str(binary), 'hybrid', '--diagnostics', str(out / 'resident-timing.jsonl')]),
    ]
    for role in ('drive', 'camera'):
        if getattr(a, role) == 'external':
            cmds.append((role, [sys.executable, str(ROOT / 'examples/module_adapters/resident.py'),
                                role, str(binary), 'template']))
    processes, logs = [], []
    terminal = None
    cpu_stream = (out / 'process-cpu.csv').open('w', newline='')
    cpu = csv.writer(cpu_stream)
    cpu.writerow(('wall_monotonic_ns', 'pid', 'ppid', 'pgid', 'lifetime_cpu_percent', 'command'))
    next_sample = 0.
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
            if time.monotonic() >= next_sample:
                now_ns = time.monotonic_ns()
                groups = {proc.pid for _, proc in processes}
                snapshot = subprocess.run(['ps', '-eo', 'pid=,ppid=,pgid=,pcpu=,comm='],
                                          capture_output=True, text=True, check=False)
                rows = [row.split(maxsplit=4) for row in snapshot.stdout.splitlines()]
                owned = {int(pid) for pid, _, pgid, _, _ in rows if int(pgid) in groups}
                while True:
                    children = {int(pid) for pid, ppid, _, _, _ in rows if int(ppid) in owned}
                    if children <= owned:
                        break
                    owned.update(children)
                for row in rows:
                    if int(row[0]) in owned:
                        cpu.writerow((now_ns, *row))
                cpu_stream.flush()
                next_sample = time.monotonic() + 2.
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
        cpu_stream.close()
    if terminal is None:
        blocked = ('mission did not finish' if (out / 'mission-truth.jsonl').stat().st_size
                   else 'waiting for Gazebo clock and Main readiness') if (out / 'mission-truth.jsonl').exists() else 'waiting for bench startup'
        if not main_seen:
            blocked += '; no Main state received'
        terminal = {'status': 'failed', 'reason': f'wall timeout: {blocked}; see bench.log, gazebo.log and resident.log'}
    (out / 'result.json').write_text(json.dumps(terminal, indent=2) + '\n')
    write_timing_summary(out, a.gui)
    print(json.dumps(terminal), flush=True)
    return 0 if terminal.get('status') == 'completed' else 1


if __name__ == '__main__': sys.exit(main())
