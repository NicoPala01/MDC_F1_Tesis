"""Local FastF1 cache checks. This module never opens a network connection."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Dict, Iterable, List

from .teammate_contrast import CacheIncomplete, require_races, zone_identity
from .teammate_preregistro import RACES_2025

# Fields the contrast needs. Presence is reported from files, never assumed.
EXPECTED_LAP_FIELDS = (
    "TrackStatus",
    "PitInTime",
    "PitOutTime",
    "Compound",
    "TyreLife",
    "Stint",
    "LapNumber",
    "LapTime",
    "Driver",
    "Team",
    "IsAccurate",
    "Deleted",
    "SpeedST",
)
EXPECTED_RESULT_FIELDS = ("Abbreviation", "TeamName", "Status")
EXPECTED_TELEMETRY_FIELDS = ("Speed", "Throttle", "Brake", "DRS", "DistanceToDriverAhead")
EXPECTED_WEATHER_FIELDS = ("Rainfall",)


def install_network_guard() -> None:
    """Any HTTP request from this process is a hard failure."""
    import requests

    def _blocked(self, method, url, *args, **kwargs):  # noqa: ANN001
        raise RuntimeError(f"companeros_equipo_2025: carga de red prohibida ({method} {url})")

    requests.sessions.Session.request = _blocked


def locate_cached_races(cache_dir: Path, races: Iterable[str] = RACES_2025) -> Dict[str, str]:
    """Map a race name to its cache directory. Missing races are simply absent."""
    root = Path(cache_dir) / "2025"
    found: Dict[str, str] = {}
    if not root.is_dir():
        return found
    for race in races:
        slug = str(race).replace(" ", "_")
        hits = sorted(root.glob(f"*_{slug}"))
        if not hits:
            hits = sorted(path for path in root.iterdir() if path.is_dir() and slug in path.name)
        if hits:
            found[str(race)] = str(hits[0])
    return found


def preregistro_commit(repo: Path) -> str:
    """Commit that introduced the pre-registration module. Empty if git cannot say."""
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%H", "--", "src/f1_style_clustering/analysis/teammate_preregistro.py"],
            cwd=repo,
            check=True,
            capture_output=True,
            text=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""
    return out.stdout.strip()


def field_inventory(files_absent: bool, columns_present: Dict[str, List[str]] | None = None) -> dict:
    """What the saved telemetry actually has. Absent files are not filled in."""
    present = columns_present or {}
    fields = {}
    for name in EXPECTED_LAP_FIELDS:
        fields[name] = _status(files_absent, name, present.get("laps"))
    for name in EXPECTED_RESULT_FIELDS:
        fields[name] = _status(files_absent, name, present.get("results"))
    for name in EXPECTED_TELEMETRY_FIELDS:
        fields[name] = _status(files_absent, name, present.get("telemetry"))
    for name in EXPECTED_WEATHER_FIELDS:
        fields[name] = _status(files_absent, name, present.get("weather"))
    return {"files_absent": bool(files_absent), "campos": fields}


def _status(files_absent: bool, name: str, columns: List[str] | None) -> str:
    if files_absent or columns is None:
        return "no_verificado_cache_ausente"
    return "presente" if name in columns else "ausente"


def zones_keeping_duplicate_numbers(corners, track_length: float | None = None) -> dict:
    """Fallback ZOIs keyed by number and apex distance.

    ``main`` keys the speed-threshold fallback by ``Turn_{Number}`` only, so a
    repeated Number overwrites the previous corner. This path does not.
    """
    from ..features.zoi import clip_and_merge_zones, disjoint_zone_bounds

    zones = {}
    for _, row in corners.iterrows():
        apex = float(row["Distance"])
        number = int(row["Number"])
        key = zone_identity(number, apex)
        bounds = disjoint_zone_bounds(apex_distance=apex, track_length=track_length)
        zones[key] = {
            **bounds,
            "apex_distance": apex,
            "corner_number": number,
            "corner_numbers": [number],
            "typology": None,
            "track_length": track_length,
            "yaml_zone_name": key,
        }
    merged = clip_and_merge_zones(zones, track_length)
    from ..features.zoi import repair_local_windows

    return repair_local_windows(merged, track_length)


def write_cache_failure(dest: Path, missing: List[str], repo: Path, cache_dir: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    payload = {
        "preregistro_commit": preregistro_commit(repo),
        "cache_dir": str(cache_dir),
        "faltan": list(missing),
        "n_faltan": len(missing),
        "descarga": False,
        "inventario": field_inventory(files_absent=True),
        "efectos": None,
        "supervivencia": None,
        "mde": None,
        "motivo": "cache_ausente",
    }
    (dest / "limitacion_cache.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def assert_cache_complete(cache_dir: Path) -> Dict[str, str]:
    found = locate_cached_races(cache_dir)
    require_races(found)
    return found


def missing_races(cache_dir: Path) -> List[str]:
    found = locate_cached_races(cache_dir)
    try:
        require_races(found)
    except CacheIncomplete as exc:
        return list(exc.missing)
    return []
