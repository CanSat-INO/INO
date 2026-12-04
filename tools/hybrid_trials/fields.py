"""Field configuration shared by the hybrid launcher and the Gazebo backend."""

from collections.abc import Callable
from dataclasses import dataclass
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class FieldSettings:
    ground_config: Path | None
    origin_wgs84: tuple[float, float, float]
    release_enu_m: tuple[float, float, float]
    goal_enu_m: tuple[float, float, float]
    terrain_mesh: Path | None = None
    terrain_visual: Path | None = None
    surface: Callable[[float, float], float] | None = None

    def geographic(self, east, north, up):
        # WGS84 meridional and prime-vertical radii around the surveyed origin.
        lat, lon, alt = self.origin_wgs84
        angle = math.radians(lat)
        e2 = 6.69437999014e-3
        den = math.sqrt(1. - e2 * math.sin(angle) ** 2)
        east_radius = 6378137. / den + alt
        north_radius = 6378137. * (1. - e2) / den ** 3 + alt
        return (lat + math.degrees(north / north_radius),
                lon + math.degrees(east / (east_radius * math.cos(angle))), alt + up)

    def ground_height(self, east, north):
        return self.surface(east, north) if self.surface else 0.


def prepare_field(name, out):
    if name == "standard":
        return FieldSettings(None, (30.4, 130.9, 0.), (0., 0., 0.), (3.6, 0., 0.))
    if name == "takezaki":
        try:
            from takezaki_field import prepare
        except ModuleNotFoundError as error:
            if error.name != "takezaki_field":
                raise
            raise ValueError("Takezaki field provider requires the B2 integration") from error
        return prepare(out)
    raise ValueError(f"unsupported field {name}")
