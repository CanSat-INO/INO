"""A test controller observes numerical sensors through the real resident worker."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]


def test_numerical_sensor_extension_and_stale_pressure(tmp_path):
    binary = tmp_path / 'resident'
    header = ROOT / 'cansat/development/tests/hybrid_sensor_controller.hpp'
    subprocess.run(['g++', '-std=c++17', '-O0', '-I' + str(ROOT / 'interfaces/include'),
                    '-I' + str(ROOT / 'cansat/development/include'),
                    '-DINO_TRIAL_CONTROLLER_HEADER="' + str(header) + '"',
                    str(ROOT / 'examples/module_adapters/resident.cpp'),
                    str(ROOT / 'cansat/development/src/DriveScaffold.cpp'),
                    str(ROOT / 'cansat/development/src/CameraScaffold.cpp'), '-o', str(binary)], check=True)
    # Existing fields and status are unchanged; the optional suffix identifies numerical samples.
    base = ('sensors 0 100 0 0 0 9.8 0 0 0 1 0 0 0 1 '
            '1 30.4 130.9 0 0 0 0 11 22 10 0 3 0 100 0 0')
    good = '100 ' + base + ' hybrid 1 1 0 100 101325'
    stale = '800000100 ' + base.replace('0 100 0 0 0 9.8', '0 800000100 0 0 0 9.8', 1).replace('3 0 100 0 0', '3 0 800000100 0 0') + ' hybrid 1 1 0 1 101325'
    for line, expected in ((good, 'capture 1 1000'), (stale, 'status NotImplemented')):
        result = subprocess.run([str(binary), 'main', 'template'], input=line+'\n', text=True,
                                capture_output=True, check=True, timeout=3)
        assert result.stdout.strip() == expected


def test_hybrid_keeps_one_controller_and_uses_simulation_ticks(tmp_path):
    binary = tmp_path / 'resident'
    header = ROOT / 'cansat/development/tests/hybrid_sensor_controller.hpp'
    subprocess.run(['g++', '-std=c++17', '-O0', '-I' + str(ROOT / 'interfaces/include'),
                    '-I' + str(ROOT / 'cansat/development/include'),
                    '-DINO_TRIAL_CONTROLLER_HEADER="' + str(header) + '"',
                    str(ROOT / 'examples/module_adapters/resident.cpp'),
                    str(ROOT / 'cansat/development/src/DriveScaffold.cpp'),
                    str(ROOT / 'cansat/development/src/CameraScaffold.cpp'), '-o', str(binary)], check=True)
    base = ('sensors 0 100 0 0 0 9.8 0 0 0 1 0 0 0 1 '
            '1 30.4 130.9 0 0 0 0 11 22 10 0 3 0 100 0 0')
    first = '100 ' + base + ' hybrid 1 1 0 100 101325 1000000000'
    second = '200 ' + base + ' hybrid 1 1 0 100 101325 1020000000'
    duplicate = '300 ' + base + ' hybrid 1 1 0 100 101325 1020000000'
    result = subprocess.run([str(binary), 'main', 'hybrid'], input='\n'.join((first, '150 hold', second, duplicate))+'\n',
                            text=True, capture_output=True, check=True, timeout=3)
    lines = result.stdout.splitlines()
    assert lines[0] == 'capture 1 1000 | state 1 generation 0'
    assert lines[1] == ''
    assert lines[2] == ' | state 2 generation 0'
    assert lines[3] == ' | state 2 generation 0'
