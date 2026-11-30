import subprocess
import sys
from pathlib import Path
import tempfile


def run(role, mode, lines):
    result = subprocess.run([sys.argv[1], role, mode], input='\n'.join(lines) + '\n',
                            capture_output=True, text=True, check=True, timeout=2)
    return result.stdout.splitlines()


def drive(now, request, sent, limits='0.1 0'):
    return f'{now} drive 11 22 10 {sent} {request} {limits} -1 0'


sensors = 'sensors 0 100 0 0 0 9.8 0 0 0 0 0'
assert run('main', 'example', [f'100 {sensors}', f'101 {sensors}', '102 idle']) == [
    'capture 1', '', '']
assert run('drive', 'example', [
    drive(20, 1, 19), drive(21, 1, 19), drive(22, 2, 21, 'nan 0'),
    drive(23, 3, 24), drive(250000030, 4, 29), drive(250000031, 5, 250000030),
    '250000032 reset', '250000033 idle',
]) == ['motor 1 0.10000000000000001 0', '', '', '', '', 'motor 5 0.10000000000000001 0', '', '']
with tempfile.TemporaryDirectory() as directory:
    left, right = (Path(directory) / name for name in ('left.png', 'right.png'))
    # The native worker consumes encoded bytes. PNG parsing belongs to the ROS bridge.
    left.write_bytes(b'left')
    right.write_bytes(b'right')
    pair = f'{bytes(left).hex()} 1 1 4 {bytes(right).hex()} 1 1 5'
    assert run('camera', 'example', [
        '100 capture_request 1', f'101 capture 1 99 7 {pair}', '102 image_received 1',
    ]) == ['', 'image_retained 1', '']


def main_snapshot(now, *, bench=22, started=10, received=None, deployed=1, gps=True):
    received = now if received is None else received
    geo = '1 30.4 130.9 0' if gps else '0'
    return (f'{now} sensors 0 {received} {deployed} 0 0 9.8 0 0 0 1 0 0 0 1 '
            f'{geo} 1 1 1 30.4001 130.9 0 11 {bench} {started} 0 2 0 {received} '
            '0 1 0 pending 8 1 0')


# Dual-role example exercises the same Main gate as the Template.
assert run('main', 'combined-example', [
    main_snapshot(100, deployed=0),
    main_snapshot(150),
    main_snapshot(200, gps=False),
    main_snapshot(250, gps=False),
    main_snapshot(300),
]) == [
    'deploy 1 1 11 22 1 100 300 1',
    'drive 1 1 11 22 2 150 300 0.059999999999999998 0',
    'stop 1 1 11 22 3 200 300 input_lost',
    '',
    'drive 1 1 11 22 4 300 300 0.059999999999999998 0',
]
reconnected = run('main', 'combined-example', [
    main_snapshot(100), '150 reset', main_snapshot(200),
    main_snapshot(250, bench=33, started=240, deployed=0), main_snapshot(300, bench=33, started=240),
])
assert [line.split()[:6] for line in reconnected if line] == [
    ['drive', '1', '1', '11', '22', '1'],
    ['drive', '1', '1', '11', '22', '2'],
    ['stop', '1', '1', '11', '33', '1'],
    ['drive', '1', '1', '11', '33', '2'],
]
expired = run('main', 'combined-example', [
    main_snapshot(800000000, received=50000000),
    main_snapshot(810000000),
    main_snapshot(820000000, received=50000000),
])
assert [line.split()[0] if line else '' for line in expired] == ['', 'drive', 'stop']
