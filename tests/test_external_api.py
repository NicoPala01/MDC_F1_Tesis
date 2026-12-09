"""Saved MultiViewer and Jolpica responses, with no network."""

import json
from pathlib import Path

from fastf1.mvapi.api import get_circuit
from fastf1.mvapi.data import get_circuit_info

import pandas as pd

from f1_style_clustering.analysis.external_api import local_api
from f1_style_clustering.analysis.teammate_contrast import classify_status, is_traffic
from f1_style_clustering.analysis.teammate_pilot import _ahead_metrics
from f1_style_clustering.analysis.teammate_zones import mark_short_exits

ROOT = Path(__file__).resolve().parents[1]


def test_saved_circuit_maps_match_the_documented_corner_counts():
    with local_api(ROOT):
        monza = get_circuit(year=2025, circuit_key=39)
        hung = get_circuit(year=2025, circuit_key=4)
        info = get_circuit_info(year=2025, circuit_key=39)
    assert len(monza["corners"]) == 11
    assert len(hung["corners"]) == 16
    assert [corner["number"] for corner in hung["corners"]].count(1) == 2
    assert info is not None
    assert len(info.corners) == 11


def test_saved_jolpica_statuses_for_the_pilot_races():
    italy = json.loads((ROOT / "data" / "external" / "jolpica_2025_r16_results.json").read_text())
    hungary = json.loads((ROOT / "data" / "external" / "jolpica_2025_r14_results.json").read_text())
    italy_status = {
        row["Driver"]["code"]: row["status"]
        for row in italy["MRData"]["RaceTable"]["Races"][0]["Results"]
    }
    assert italy_status["ALO"] == "Retired"
    assert italy_status["HUL"] == "Did not start"
    assert italy_status["STR"] == "Lapped"
    assert classify_status("Retired", 24) == "dnf"
    assert classify_status("Did not start", 0) == "dns"
    assert classify_status("Lapped", 52) == "finish"
    hung_status = {
        row["Driver"]["code"]: row["status"]
        for row in hungary["MRData"]["RaceTable"]["Races"][0]["Results"]
    }
    assert hung_status["BEA"] == "Retired"


class _Lap:
    def get_telemetry(self):
        # Last sample is a clear 4 s. One sample in the middle is 0.2 s.
        # The pre-registration uses the finite minimum of the whole lap.
        return pd.DataFrame(
            {
                "DistanceToDriverAhead": [200.0, 10.0, 220.0],
                "Speed": [180.0, 180.0, 180.0],
                "DriverAhead": ["44", "44", "44"],
            }
        )


def test_traffic_gap_is_the_minimum_over_the_whole_lap():
    _min_m, min_s, _mate = _ahead_metrics(_Lap(), "44")
    last = 220.0 / (180.0 / 3.6)
    assert min_s < 1.5
    assert last > 1.5
    assert is_traffic(min_s, 1.5) is True
    assert is_traffic(last, 1.5) is False


def test_short_exit_windows_are_not_filled_in():
    frame = pd.DataFrame(
        {
            "n_exit": [0, 3, 4],
            "throttle_attack": [1.0, 2.0, 3.0],
            "full_throttle_frac": [0.1, 0.2, 0.3],
            "trail_brake_frac": [0.4, 0.5, 0.6],
        }
    )
    marked = mark_short_exits(frame)
    assert marked["throttle_attack"].isna().tolist() == [True, True, False]
    assert marked["full_throttle_frac"].isna().tolist() == [True, True, False]
    assert marked["trail_brake_frac"].tolist() == [0.4, 0.5, 0.6]
