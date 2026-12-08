"""Link the selected module's original SDK sources into the ESP32 image."""
from pathlib import Path

Import("env")

project = Path(env.subst("$PROJECT_DIR"))
repo = project.parents[1]
sdk = repo / "cansat" / "development"
sources = {
    "main": ["MainScaffold.cpp"],
    "camera": ["CameraScaffold.cpp"],
    "drive": ["DriveScaffold.cpp", "DriveKinematics.cpp"],
}[project.name]
env.Append(CPPPATH=[str(sdk / "include"), str(repo / "interfaces" / "include")])
env.BuildSources(
    "$BUILD_DIR/ino_sdk",
    str(sdk / "src"),
    src_filter=["-<*>"] + [f"+<{name}>" for name in sources],
)
