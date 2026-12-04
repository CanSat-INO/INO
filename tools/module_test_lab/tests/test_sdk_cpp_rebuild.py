"""Changing a separate participant implementation must affect a rebuilt binary."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]


def test_rebuild_uses_cpp_implementation(tmp_path):
    source = tmp_path / 'MainScaffold.cpp'
    source.write_text((ROOT / 'cansat/development/src/MainScaffold.cpp').read_text())
    harness = tmp_path / 'main.cpp'
    harness.write_text('#include "MainScaffold.h"\n#include <iostream>\n'
                       'int main(){MainScaffold c; std::cout << int(c.update({}, .05f).diagnostic);}\n')
    binary = tmp_path / 'worker'
    command = ['g++', '-std=c++17', '-I' + str(ROOT / 'cansat/development/include'),
               '-I' + str(ROOT / 'interfaces/include'), str(harness), str(source), '-o', str(binary)]
    subprocess.run(command, check=True)
    before = subprocess.check_output([str(binary)], text=True)
    original = source.read_text()
    assert '    return {};' in original
    source.write_text(original.replace('    return {};',
                      '    MainOutputs out; out.diagnostic = ino::Error::None; return out;', 1))
    subprocess.run(command, check=True)
    after = subprocess.check_output([str(binary)], text=True)
    assert before != after
    assert after == '0'
