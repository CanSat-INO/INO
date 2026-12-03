"""Keep RViz and a saved-cloud publisher together in an owned session."""
import argparse
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml
from replay_cloud import load_cloud

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('cloud', type=Path)
parser.add_argument('--frame')
args = parser.parse_args()
_, frame = load_cloud(args.cloud, args.frame)
config = yaml.safe_load((root / 'config/stereo.rviz').read_text())
manager = config['Visualization Manager']
manager['Global Options']['Fixed Frame'] = frame
for item in manager['Displays']:
    if item.get('Name') == 'SLAM Map cloud':
        # Saved cloud.npz carries XYZ only, so no RGB field is available.
        item['Color Transformer'] = 'FlatColor'
    elif item.get('Name') != 'Grid':
        item['Enabled'] = False

processes = []
exit_code = 1
with tempfile.TemporaryDirectory(prefix='ino-cloud-view-') as temp:
    config_path = Path(temp) / 'replay.rviz'
    config_path.write_text(yaml.safe_dump(config, sort_keys=False))
    try:
        command = [sys.executable, str(root / 'tools/replay_cloud.py'), str(args.cloud)]
        if args.frame:
            command.extend(('--frame', args.frame))
        processes.append(subprocess.Popen(command))
        rviz_env = os.environ.copy()
        # Ogre's GLX window requires X11 when running under WSLg.
        if Path('/mnt/wslg').is_dir() and rviz_env.get('DISPLAY'):
            rviz_env['QT_QPA_PLATFORM'] = 'xcb'
        processes.append(subprocess.Popen(['rviz2', '-d', str(config_path)], env=rviz_env))
        while all(process.poll() is None for process in processes):
            try:
                processes[0].wait(timeout=.5)
            except subprocess.TimeoutExpired:
                pass
        exit_code = next((p.returncode for p in processes if p.poll() is not None), 0)
    except KeyboardInterrupt:
        exit_code = 0
    finally:
        for process in processes:
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()

sys.exit(exit_code)
