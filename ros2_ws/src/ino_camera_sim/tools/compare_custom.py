"""Run a reproducible grid of existing camera cases, retaining partial results."""
import argparse
import itertools
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys

import yaml
from design_config import ROOT, load

ALLOWED = {'camera.baseline_m', 'camera.height_m', 'camera.pitch_down_deg',
           'camera.forward_m', 'camera.width', 'camera.height', 'capture.mode',
           'stereo.max_disparity', 'world.seed', 'capture.seed'}


def cases(base, dimensions, mode):
    keys = list(dimensions)
    if not keys or any(key not in ALLOWED or not isinstance(dimensions[key], list) or not dimensions[key] for key in keys):
        raise ValueError('比較項目と値を指定してください。')
    lengths = [len(dimensions[key]) for key in keys]
    count = math.prod(lengths) if mode == 'grid' else sum(lengths)
    if count > 128:
        raise ValueError('比較ケースは128件以下にしてください。')
    if mode == 'grid':
        changes = [dict(zip(keys, values)) for values in itertools.product(*(dimensions[k] for k in keys))]
    else:
        changes = [{key: value} for key in keys for value in dimensions[key]]
    validated = []
    for change in changes:
        overrides = [f'{key}={json.dumps(value, ensure_ascii=False)}' for key,value in change.items()]
        validated.append((change, load(base, overrides)))
    return validated


def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--matrix', required=True, help='JSON object mapping setting names to value lists')
    parser.add_argument('--mode', choices=('grid', 'one-factor'), default='grid')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--wall-timeout', type=float, default=600)
    args = parser.parse_args()
    try:
        plan = cases(args.config, json.loads(args.matrix), args.mode)
        if args.wall_timeout <= 0:
            raise ValueError('timeout must be positive')
        args.out.mkdir(parents=True, exist_ok=False)
    except (ValueError, OSError, TypeError, KeyError) as error:
        parser.exit(2, f'比較条件エラー: {error}\n')
    stopping = False
    def stop(_signum, _frame):
        nonlocal stopping
        stopping = True
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    summary = {'state': 'running', 'total': len(plan), 'cases': []}
    save(args.out / 'summary.json', summary)
    for index, (change, cfg) in enumerate(plan, 1):
        if stopping:
            break
        folder = args.out / f'case-{index:04d}'
        folder.mkdir()
        config = folder / 'input.yaml'
        config.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding='utf-8')
        print(json.dumps({'case': index, 'total': len(plan), 'changes': change}, ensure_ascii=False), flush=True)
        with (folder / 'runner.log').open('w') as log:
            child = subprocess.Popen([sys.executable, str(ROOT / 'tools/run_case.py'),
                                      '--config', str(config), '--runtime', str(folder),
                                      '--wall-timeout', str(args.wall_timeout)],
                                     stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            while child.poll() is None and not stopping:
                try: child.wait(timeout=.2)
                except subprocess.TimeoutExpired: pass
            if stopping and child.poll() is None:
                os.killpg(child.pid, signal.SIGINT)
                try: child.wait(timeout=50)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()
        result = folder / 'result.json'
        metrics = json.loads(result.read_text()) if result.is_file() else None
        summary['cases'].append({'index': index, 'changes': change, 'folder': folder.name,
                                 'exit_code': child.returncode, 'result': metrics})
        save(args.out / 'summary.json', summary)
    failed = any(c['exit_code'] != 0 for c in summary['cases'])
    summary['state'] = 'cancelled' if stopping else 'failed' if failed else 'completed'
    save(args.out / 'summary.json', summary)
    return 130 if stopping else (1 if failed else 0)


if __name__ == '__main__':
    sys.exit(main())
