"""Compile Drive SDK sources in the firmware build without copying them."""
from pathlib import Path

Import("env")

repo = Path(env.subst("$PROJECT_DIR")).parents[1]
sdk = repo / "cansat" / "development"
env.Append(CPPPATH=[str(sdk / "include"), str(repo / "interfaces" / "include")])
env.BuildSources(
    "$BUILD_DIR/ino_drive_sdk",
    str(sdk / "src"),
    src_filter=["-<*>", "+<DriveScaffold.cpp>", "+<DriveKinematics.cpp>"],
)
