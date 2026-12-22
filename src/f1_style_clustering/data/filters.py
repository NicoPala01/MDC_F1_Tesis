"""Canonical FastF1 lap filters.

    pick_accurate ∩ pick_wo_box ∩ pick_not_deleted ∩ pick_track_status('1')

``pick_quicklaps`` is opt-in push mode. Missing ``pick_*`` methods raise
``MissingCanonicalPickError``.
"""

from typing import Any, Optional

import pandas as pd
from fastf1.core import Laps, Session

GREEN_TRACK_STATUS = "1"


class MissingCanonicalPickError(ValueError):
    """Raised when a required FastF1 pick_* method is absent (fail-closed)."""


def _as_laps(source: Any):
    """Accept a FastF1 Session, Laps object, or test double with pick_* methods."""
    if source is None:
        raise ValueError("laps/session source is required")
    if hasattr(source, "pick_accurate"):
        return source
    if hasattr(source, "laps"):
        return source.laps
    return source


def _coerce_deleted_flag(laps):
    """Make ``Deleted`` a real boolean before ``pick_not_deleted``.

    FastF1 inverts the column with ``~``. A missing flag (None, when race
    control was not loaded) is not a deleted lap, and ``~ None`` raises.
    Confirmed deletions stay excluded.
    """
    columns = getattr(laps, "columns", [])
    if "Deleted" not in columns:
        return laps
    deleted = laps["Deleted"]
    if not deleted.isna().any() and pd.api.types.is_bool_dtype(deleted):
        return laps
    cleaned = deleted.map(lambda value: bool(value) if value is True or value is False or value == 1 else False)
    if hasattr(laps, "copy"):
        laps = laps.copy()
    laps["Deleted"] = cleaned.astype(bool)
    return laps


def _require_pick(laps, method: str, *args, **kwargs):
    """Call a canonical pick_* method or fail closed (no silent skip)."""
    fn = getattr(laps, method, None)
    if fn is None:
        raise MissingCanonicalPickError(
            f"Required FastF1 method {method}() is missing on {type(laps).__name__}; "
            "fail-closed (no silent skip)."
        )
    if getattr(laps, "empty", False):
        return laps
    return fn(*args, **kwargs)


def filter_canonical_laps(
    source: Any,
    driver: Optional[str] = None,
    push_mode: bool = False,
    require_accurate: bool = True,
    exclude_box: bool = True,
    exclude_deleted: bool = True,
    green_only: bool = True,
    compound: Optional[str] = None,
) -> Any:
    """Apply FastF1 canonical lap filters."""
    laps = _as_laps(source)

    if driver is not None:
        if hasattr(laps, "pick_drivers"):
            laps = laps.pick_drivers(driver)
        elif hasattr(laps, "pick_driver"):
            laps = laps.pick_driver(driver)
        elif hasattr(laps, "__getitem__") and "Driver" in getattr(laps, "columns", []):
            try:
                laps = laps[laps["Driver"] == driver]
            except Exception:
                pass

    if require_accurate:
        laps = _require_pick(laps, "pick_accurate")

    if exclude_box:
        laps = _require_pick(laps, "pick_wo_box")

    if exclude_deleted:
        laps = _coerce_deleted_flag(laps)
        laps = _require_pick(laps, "pick_not_deleted")

    if green_only:
        laps = _require_pick(laps, "pick_track_status", GREEN_TRACK_STATUS, how="equals")

    if push_mode:
        laps = _require_pick(laps, "pick_quicklaps")

    if compound is not None:
        if hasattr(laps, "pick_compounds"):
            laps = laps.pick_compounds(compound)
        elif hasattr(laps, "__getitem__") and "Compound" in getattr(laps, "columns", []):
            laps = laps[laps["Compound"].str.upper() == compound.upper()]

    return laps


def apply_min_valid_laps(
    laps: Any,
    min_laps: int = 3,
    driver_col: str = "Driver",
) -> Any:
    """Drop drivers with fewer than ``min_laps`` remaining after canonical filters."""
    if min_laps is None or min_laps <= 0:
        return laps

    if hasattr(laps, "_df"):
        df = laps._df
        counts = df[driver_col].value_counts()
        keep = counts[counts >= int(min_laps)].index
        return type(laps)(df[df[driver_col].isin(keep)])

    if isinstance(laps, pd.DataFrame):
        if driver_col not in laps.columns:
            return laps
        counts = laps[driver_col].value_counts()
        keep = counts[counts >= int(min_laps)].index
        return laps[laps[driver_col].isin(keep)]

    # FastF1 Laps is a DataFrame subclass
    try:
        if driver_col in laps.columns:
            counts = laps[driver_col].value_counts()
            keep = counts[counts >= int(min_laps)].index
            return laps[laps[driver_col].isin(keep)]
    except Exception:
        pass
    return laps


def filter_clean_laps(
    session: Session,
    driver: Optional[str] = None,
    quick_laps_only: bool = False,
    accurate_only: bool = True,
    exclude_pit: bool = True,
    exclude_safety_car: bool = True,
    exclude_yellow_flags: bool = True,
    compound: Optional[str] = None,
    push_mode: Optional[bool] = None,
) -> Laps:
    """Filter session laps. ``pick_quicklaps`` is opt-in push mode."""
    use_push = bool(push_mode) if push_mode is not None else bool(quick_laps_only)
    return filter_canonical_laps(
        session,
        driver=driver,
        push_mode=use_push,
        require_accurate=accurate_only,
        exclude_box=exclude_pit,
        exclude_deleted=True,
        green_only=exclude_safety_car or exclude_yellow_flags,
        compound=compound,
    )


def get_driver_valid_laps(
    session: Session,
    driver_code: str,
    min_laps: int = 1,
    quick_laps_only: bool = False,
    push_mode: Optional[bool] = None,
) -> Laps:
    """Retrieve canonical valid laps for a single driver."""
    use_push = bool(push_mode) if push_mode is not None else bool(quick_laps_only)
    clean_laps = filter_canonical_laps(
        session,
        driver=driver_code,
        push_mode=use_push,
        require_accurate=True,
    )
    if min_laps > 1:
        n = len(clean_laps) if clean_laps is not None else 0
        if n < min_laps:
            return clean_laps.iloc[0:0] if hasattr(clean_laps, "iloc") else clean_laps
    return clean_laps
