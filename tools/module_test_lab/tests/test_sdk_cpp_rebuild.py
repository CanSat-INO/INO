"""Rebuild and common tests use isolated test implementations, never owner source text."""
from pathlib import Path
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[3]
ROLES = ('Main', 'Drive', 'Camera')


def fixture(role, diagnostic):
    return (f'#include "{role}Scaffold.h"\n'
            f'{role}Outputs {role}Scaffold::update(const {role}Inputs&, float) {{\n'
            f'    {role}Outputs result{{}}; result.diagnostic = ino::Error::{diagnostic}; return result;\n'
            '}\n')


@pytest.mark.parametrize('role', ROLES)
def test_rebuild_uses_cpp_implementation(tmp_path, role):
    source = tmp_path / f'{role}Scaffold.cpp'
    source.write_text(fixture(role, 'NotImplemented'))
    harness = tmp_path / 'main.cpp'
    harness.write_text(f'#include "{role}Scaffold.h"\n#include <iostream>\n'
                       f'int main(){{{role}Scaffold c; std::cout << int(c.update({role}Inputs{{}}, .05f).diagnostic);}}\n')
    binary = tmp_path / 'worker'
    command = ['g++', '-std=c++17', '-I' + str(ROOT / 'cansat/development/include'),
               '-I' + str(ROOT / 'interfaces/include'), str(harness), str(source), '-o', str(binary)]
    subprocess.run(command, check=True)
    before = subprocess.check_output([str(binary)], text=True)
    source.write_text(fixture(role, 'None'))
    subprocess.run(command, check=True)
    after = subprocess.check_output([str(binary)], text=True)
    assert before != after
    assert after == '0'


def test_common_tests_accept_implemented_roles(tmp_path):
    # A disposable source tree protects owner code and proves the unmodified common
    # smoke, SDK safety and Resident Example tests accept non-default update results.
    dest = tmp_path / 'repo'
    shutil.copytree(ROOT / 'cansat/development', dest / 'cansat/development')
    shutil.copytree(ROOT / 'interfaces/include', dest / 'interfaces/include')
    (dest / 'examples/module_adapters').mkdir(parents=True)
    shutil.copy2(ROOT / 'examples/module_adapters/resident.cpp', dest / 'examples/module_adapters/resident.cpp')
    (dest / 'tools/sim_trials/controllers').mkdir(parents=True)
    shutil.copy2(ROOT / 'tools/sim_trials/controllers/numerical_main.hpp',
                 dest / 'tools/sim_trials/controllers/numerical_main.hpp')
    for role in ROLES:
        (dest / f'cansat/development/src/{role}Scaffold.cpp').write_text(fixture(role, 'None'))
        # Owner smoke files may contain owner-specific assertions. Test the common
        # linkage contract with independent call-only harnesses instead.
        (dest / f'cansat/development/tests/{role.lower()}_smoke.cpp').write_text(
            f'#include "{role}Scaffold.h"\n'
            f'int main(){{{role}Scaffold c; (void)c.update({role}Inputs{{}}, .05f);}}\n')
    build = tmp_path / 'build'
    subprocess.run(['cmake', '-S', str(dest / 'cansat/development'), '-B', str(build)], check=True, capture_output=True)
    subprocess.run(['cmake', '--build', str(build), '-j', '2'], check=True, capture_output=True)
    subprocess.run(['ctest', '--test-dir', str(build), '--output-on-failure', '-R',
                    '^(main_scaffold|drive_scaffold|camera_scaffold|ino_sdk|ino_resident)$'],
                   check=True, capture_output=True)
