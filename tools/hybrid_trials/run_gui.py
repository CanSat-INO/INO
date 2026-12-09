"""Project-scoped GUI supervisor; numerical/physics logic stays in the runner."""
import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/module_test_lab'))
from trial_contract import Artifact, MANIFEST, TrialInput, TrialRun, Versions


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--project-id')
    p.add_argument('--headless', action='store_true')
    p.add_argument('--progress-jsonl', action='store_true')
    p.add_argument('--field', choices=['standard'], default='standard')
    p.add_argument('--start-phase', choices=['power-on'], default='power-on')
    p.add_argument('--controller', choices=['reference', 'sdk'], default='reference')
    p.add_argument('--main', choices=['external'], default='external')
    p.add_argument('--drive', choices=['mock', 'external'], default='mock')
    p.add_argument('--camera', choices=['mock', 'external'], default='mock')
    for name, default in [('height-m', .5), ('lift-duration-s', 3.), ('wind-east-mps', 0.),
                          ('wind-north-mps', 0.), ('goal-east-m', .25), ('goal-north-m', 0.)]:
        p.add_argument('--' + name, type=float, default=default)
    p.add_argument('--seed', type=int, default=27)
    a = p.parse_args()
    if a.out.exists(): p.error('output already exists')
    settings = {k: getattr(a, k) for k in ('height_m', 'lift_duration_s', 'wind_east_mps',
                                            'wind_north_mps', 'goal_east_m', 'goal_north_m')}
    inp = TrialInput('ino', 'crane', a.field, 'gazebo-hybrid', a.controller, 'nominal', a.seed,
                     {**settings, 'drive': a.drive, 'camera': a.camera})
    run = TrialRun(uuid4().hex, a.project_id, (inp,), versions=Versions(controller=a.controller, model='hybrid-prototype'))
    def emit(value):
        if a.out.is_dir():
            temp = a.out / (MANIFEST + '.tmp'); temp.write_text(value.to_json()); temp.replace(a.out / MANIFEST)
        if a.progress_jsonl: print(value.to_json(), end='', flush=True)
    emit(run)
    stop = False
    def request_stop(_sig, _frame):
        nonlocal stop
        stop = True
    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    cmd = ['bash', str(ROOT / 'tools/hybrid_trials/run_reference.sh'), '--out', str(a.out),
           '--seed', str(a.seed), '--controller', a.controller,
           '--drive', a.drive, '--camera', a.camera]
    if not a.headless:
        cmd.append('--gui')
    for key, value in settings.items(): cmd.extend(('--' + key.replace('_', '-'), str(value)))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    log_path = a.out.parent / 'hybrid-launch.log'
    with log_path.open('w') as log:
        child = subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        run = run.update('running'); emit(run)
        try:
            while child.poll() is None and not stop:
                if a.out.is_dir() and not (a.out / MANIFEST).exists(): emit(run)
                time.sleep(.2)
            if stop and child.poll() is None:
                os.killpg(child.pid, signal.SIGINT)
                try: child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGTERM)
                    try: child.wait(timeout=5)
                    except subprocess.TimeoutExpired: os.killpg(child.pid, signal.SIGKILL); child.wait()
        finally:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM); child.wait(timeout=10)
    a.out.mkdir(parents=True, exist_ok=True)
    paths = [('result', 'result.json'), ('events', 'module-events.jsonl'), ('truth', 'mission-truth.jsonl'),
             ('settings', 'spec.json'), ('provenance', 'controller-build.json'), ('timing-summary', 'timing-summary.json'), ('resident-timing', 'resident-timing.jsonl'),
             ('bench-clock', 'bench-clock.csv'), ('process-cpu', 'process-cpu.csv'), ('build-log', 'build.log'), ('gazebo-log', 'gazebo.log'), ('adapter-log', 'resident.log'), ('bench-log', 'bench.log'), ('drive-log', 'drive.log'), ('camera-log', 'camera.log')]
    for side in ('left.png', 'right.png'):
        paths.extend([('image', str(path.relative_to(a.out))) for path in sorted((a.out / 'ground').glob('*/' + side))])
    artifacts = tuple(Artifact(kind, path) for kind, path in paths if (a.out / path).is_file())
    try: result = json.loads((a.out / 'result.json').read_text())
    except (OSError, ValueError): result = {}
    state = 'cancelled' if stop else 'completed' if child.returncode == 0 and result.get('status') == 'completed' else 'failed'
    reason = None if state == 'completed' else str(result.get('reason') or ('interrupted' if stop else f'runner exited ({child.returncode}); see {log_path}'))
    try:
        build = json.loads((a.out / 'controller-build.json').read_text())
        run = replace(run, versions=replace(run.versions, code=build.get('commit')))
    except (OSError, ValueError):
        pass
    run = run.update(state, finished_trials=1 if state == 'completed' else 0, reason=reason, artifacts=artifacts)
    emit(run)
    return 0 if state == 'completed' else 130 if state == 'cancelled' else 1


if __name__ == '__main__': sys.exit(main())
