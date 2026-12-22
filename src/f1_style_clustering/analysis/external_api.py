"""Serve the saved MultiViewer and Jolpica responses without a network call.

FastF1 asks for both through ``Cache.requests_get``. This replaces that
function for the four URLs stored in ``data/external/`` and leaves every
other URL on the original path (offline mode still refuses those).
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from fastf1.req import Cache


class LocalResponse:
    """Enough of a ``requests`` response for FastF1's cache readers."""

    def __init__(self, payload: bytes):
        self.content = payload
        self.status_code = 200
        self.reason = "OK"

    def json(self):
        return json.loads(self.content.decode("utf-8"))


def external_dir(root: Path | None = None) -> Path:
    if root is None:
        root = Path(__file__).resolve().parents[3]
    return Path(root) / "data" / "external"


def _url_key(url) -> str:
    if isinstance(url, (list, tuple)):
        url = url[0]
    return str(url).split("?", 1)[0]


def response_map(root: Path | None = None) -> dict[str, Path]:
    folder = external_dir(root)
    return {
        "https://api.multiviewer.app/api/v1/circuits/39/2025": folder / "multiviewer_circuit39_2025_monza.json",
        "https://api.multiviewer.app/api/v1/circuits/4/2025": folder / "multiviewer_circuit4_2025_hungaroring.json",
        "https://api.jolpi.ca/ergast/f1/2025/16/results.json": folder / "jolpica_2025_r16_results.json",
        "https://api.jolpi.ca/ergast/f1/2025/14/results.json": folder / "jolpica_2025_r14_results.json",
    }


@contextmanager
def local_api(root: Path | None = None) -> Iterator[dict[str, Path]]:
    """Point FastF1's cached GET at the saved files for the duration of the block."""
    mapping = response_map(root)
    missing = [str(path) for path in mapping.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError("Faltan respuestas guardadas: " + ", ".join(missing))
    blobs = {url: path.read_bytes() for url, path in mapping.items()}
    original = Cache.requests_get

    def _patched(cls, url, **kwargs):
        key = _url_key(url)
        if key in blobs:
            return LocalResponse(blobs[key])
        return original.__func__(cls, url, **kwargs)

    Cache.requests_get = classmethod(_patched)
    try:
        yield mapping
    finally:
        Cache.requests_get = original
