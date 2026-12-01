"""CanSat用PlatformIOプロジェクトの静的な構成判定。"""

import argparse
import configparser
import os
import re
from pathlib import Path

IGNORED = {
    ".git", ".pio", ".venv", "venv",
    "__pycache__", "node_modules",
}


def find_projects(root):
    projects = []

    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in IGNORED]

        relative = Path(current).relative_to(root)

        if len(relative.parts) > 6:
            dirs[:] = []
            continue

        if "platformio.ini" in files:
            projects.append(Path(current))

    return sorted(projects)


def effective_filter(config, section):
    """build_src_filterの明示設定とextendsを参照する。"""
    visited = set()

    def resolve(name):
        if name in visited or name not in config:
            return None

        visited.add(name)
        current = config[name]

        own = current.get("build_src_filter", fallback=None)
        if own:
            return own

        parents = current.get("extends", fallback="")

        for parent in re.split(r"[,\s]+", parents.strip()):
            if parent:
                inherited = resolve(parent)
                if inherited:
                    return inherited

        return None

    return resolve(section) or (
        config["env"].get("build_src_filter", fallback="")
        if config.has_section("env")
        else ""
    )


def classify(project, env_name, source_filter):
    """役割の候補を判定。実行可能性の保証ではない。"""
    name = env_name.lower()
    # 除外指定 -<...> は分類の根拠にしない
    # 追加指定 +<...> のパスだけを確認する
    filt = " ".join(
        re.findall(r"\+<([^>]+)>", source_filter.lower())
    )

    controller = (
        project / "src/MissionController.cpp"
    ).is_file()

    states = (
        project / "src/MissionState.cpp"
    ).is_file()

    interface = project / "include/MissionController.h"

    has_interface = False

    if interface.is_file():
        text = interface.read_text(
            encoding="utf-8", errors="replace"
        )
        has_interface = bool(re.search(
            r"void\s+update\s*\(\s*"
            r"const\s+CanSatData_t\s*&",
            text,
        ))

    if "bringup/" in filt:
        if "motor" in name:
            return "モーター単体", "実機依存・仮想試験は別途対応"
        return "センサー単体", "実機依存・仮想試験は別途対応"

    if "receiver/" in filt:
        return "通信受信", "通信解析アダプターが必要"

    if (
        controller and states and has_interface
        and "missioncontroller.cpp" in filt
        and "missionstate.cpp" in filt
    ):
        if "mock" in name:
            role = "ミッション制御・模擬環境"
        else:
            role = "ミッション制御・統合"

        return role, "実C++判断ロジックの試験候補"

    if "tasks/" in filt and "main.cpp" in filt:
        return "センサータスク統合", "実機依存・別アダプターが必要"

    if (project / "src/Telemetry.cpp").is_file():
        return "テレメトリ例", "データ形式・ログ確認が中心"

    return "未分類", "コードの追加確認が必要"


def inspect_project(project):
    config = configparser.ConfigParser(
        interpolation=None,
        strict=False,
    )

    files = config.read(
        project / "platformio.ini",
        encoding="utf-8",
    )

    if not files:
        raise ValueError("platformio.ini を読み込めません")

    profiles = []

    for section in config.sections():
        if not section.startswith("env:"):
            continue

        env_name = section.removeprefix("env:")
        source_filter = effective_filter(config, section)

        role, support = classify(
            project, env_name, source_filter
        )

        profiles.append({
            "environment": env_name,
            "role": role,
            "support": support,
        })

    return profiles


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--root",
        default=str(Path.home() / "INO-module-lab"),
    )
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()

    if not root.is_dir():
        parser.error("指定したフォルダが存在しません")

    projects = find_projects(root)

    for project in projects:
        print("\n" + "=" * 64)
        print("PROJECT:", project.relative_to(root))
        print("=" * 64)

        try:
            profiles = inspect_project(project)
        except (OSError, ValueError, configparser.Error) as exc:
            print("解析エラー:", exc)
            continue

        for profile in profiles:
            print(
                f"[{profile['environment']}]"
                f"\n  種別: {profile['role']}"
                f"\n  判定: {profile['support']}"
            )

    print("\n検出プロジェクト数:", len(projects))
    print("注: 静的解析であり、ビルド・実行試験ではありません")


if __name__ == "__main__":
    main()
