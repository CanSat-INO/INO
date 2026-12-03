"""Keep RViz and a saved-cloud publisher together in an owned session."""
import signal
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
processes = []
try:
    processes.append(subprocess.Popen([sys.executable, str(root / 'tools/replay_cloud.py'), *sys.argv[1:]]))
    processes.append(subprocess.Popen(['rviz2', '-d', str(root / 'config/stereo.rviz')]))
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
