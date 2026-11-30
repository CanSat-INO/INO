import subprocess
import sys


def run(role, mode, lines):
    result = subprocess.run([sys.argv[1], role, mode], input='\n'.join(lines) + '\n',
                            capture_output=True, text=True, check=True, timeout=2)
    return result.stdout.splitlines()


def drive(now, request, sent, limits='0.1 0'):
    return f'{now} drive 11 22 10 {sent} {request} {limits} -1 0'


sensors = 'sensors 0 100 0 0 0 9.8 0 0 0 0 0'
assert run('main', 'example', [f'100 {sensors}', f'101 {sensors}', '102 idle']) == [
    'capture 1', '', '']
assert run('main', 'template', [f'100 {sensors}']) == ['status NotImplemented']
assert run('drive', 'template', [drive(20, 1, 19)]) == ['status NotImplemented']
assert run('drive', 'example', [
    drive(20, 1, 19), drive(21, 1, 19), drive(22, 2, 21, 'nan 0'),
    drive(23, 3, 24), drive(250000030, 4, 29), drive(250000031, 5, 250000030),
    '250000032 reset', '250000033 idle',
]) == ['motor 1 0.10000000000000001 0', '', '', '', '', 'motor 5 0.10000000000000001 0', '', '']
assert run('camera', 'template', ['100 capture_request 1', '101 capture_request 1']) == [
    'status NotImplemented', '']
