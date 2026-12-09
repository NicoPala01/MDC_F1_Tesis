#!/usr/bin/env python3
"""Teammate contrasts for the 2025 season.

Reads only a local FastF1 cache. A missing race aborts the run. The
pre-registration in ``docs/preregistro_companeros_2025.md`` is not revised here.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from f1_style_clustering.analysis.teammate_cache import (  # noqa: E402
    assert_cache_complete,
    install_network_guard,
    missing_races,
    write_cache_failure,
)
from f1_style_clustering.analysis.teammate_contrast import CacheIncomplete  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Contraste entre compañeros, temporada 2025")
    parser.add_argument("--cache", default=str(ROOT / "cache"))
    parser.add_argument("--out", default=str(ROOT / "docs" / "companeros_equipo_2025"))
    parser.add_argument(
        "--piloto",
        action="store_true",
        help="Dos carreras en caché. No aplica el mínimo de 8 carreras. No es confirmatorio.",
    )
    args = parser.parse_args(argv)
    cache = Path(args.cache)
    out = Path(args.out)
    if args.piloto:
        from f1_style_clustering.analysis.external_api import local_api
        from f1_style_clustering.analysis.teammate_pilot import run_pilot, write_pilot_manifest
        from f1_style_clustering.analysis.teammate_zones import run_zone_pilot

        dest = out / "piloto" if out.name != "piloto" else out
        with local_api(ROOT):
            if not (dest / "vueltas.csv").is_file():
                run_pilot(cache, dest)
            run_zone_pilot(cache, dest, repo=ROOT)
        write_pilot_manifest(dest)
        print(f"piloto escrito en {dest}", file=sys.stderr)
        return 0
    install_network_guard()
    try:
        assert_cache_complete(cache)
    except CacheIncomplete as exc:
        write_cache_failure(out, list(exc.missing), ROOT, cache)
        from f1_style_clustering.analysis.teammate_published import run_published

        run_published(ROOT, out)
        print(
            "caché ausente; la corrida usa los CSV versionados de docs/perfil_continuo_2025/",
            file=sys.stderr,
        )
        return 0
    # Every race directory is present. Loading still goes through the guard:
    # a cache miss that reaches the network aborts instead of downloading.
    from f1_style_clustering.analysis.teammate_extract import analyze_cached_season

    try:
        analyze_cached_season(cache, out)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
