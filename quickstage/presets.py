# SPDX-License-Identifier: GPL-3.0-or-later
"""Preset data: loaded from the bundled presets.json (single source of truth)."""

import json
import os

PRESETS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presets.json")

ROLES = ("key", "fill", "rim")
LIGHT_FIELDS = (
    "enabled", "shape", "azimuth_deg", "elevation_deg", "distance_mult", "size_mult",
    "size_x_mult", "size_y_mult", "intensity_ratio", "kelvin", "spread_deg",
    "edge_feathering", "gradient_type", "gradient_rolloff", "gradient_angle_deg",
)
GOBO_PATTERNS = ("Venetian Blinds", "Window Mullions", "Dappled Foliage")
GRADIENT_TYPES = ("NONE", "LINEAR", "RADIAL")


def _load(path=PRESETS_PATH):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def validate(data):
    """Raise ValueError if the preset file is malformed. Returns data."""
    if data.get("schema") != "quickstage.presets/1":
        raise ValueError("unknown preset schema")
    c = data["constants"]
    for k in ("R_min_m", "base_watts_per_m2", "elevation_limits_deg",
              "gobo_card_distance_frac", "gobo_max_key_spread_deg"):
        if k not in c:
            raise ValueError("missing constant " + k)
    ids = [p["id"] for p in data["presets"]]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate preset ids")
    if data["default_preset"] not in ids:
        raise ValueError("default preset missing")
    for p in data["presets"]:
        for role in ROLES:
            light = p["lights"][role]
            for f in LIGHT_FIELDS:
                if f not in light:
                    raise ValueError("%s.%s missing %s" % (p["id"], role, f))
            if light["gradient_type"] not in GRADIENT_TYPES:
                raise ValueError("bad gradient_type in " + p["id"])
            if light["gradient_type"] == "LINEAR" and light["gradient_angle_deg"] is None:
                raise ValueError("LINEAR gradient needs an angle in " + p["id"])
        if p["gobo"]["pattern"] not in GOBO_PATTERNS:
            raise ValueError("bad gobo pattern in " + p["id"])
        for k in ("color_linear", "roughness", "shadow_catcher"):
            if k not in p["cyc"]:
                raise ValueError("cyc missing %s in %s" % (k, p["id"]))
    return data


DATA = validate(_load())
CONSTANTS = DATA["constants"]
DEFAULT_PRESET = DATA["default_preset"]
PRESET_ORDER = tuple(p["id"] for p in DATA["presets"])
PRESETS = {p["id"]: p for p in DATA["presets"]}


def base_watts():
    return float(CONSTANTS["base_watts_per_m2"])


def r_min():
    return float(CONSTANTS["R_min_m"])


def elevation_limits():
    lo, hi = CONSTANTS["elevation_limits_deg"]
    return float(lo), float(hi)


def gobo_distance_frac():
    return float(CONSTANTS["gobo_card_distance_frac"])


def gobo_max_spread():
    return float(CONSTANTS["gobo_max_key_spread_deg"])


def spread_comp_table():
    return CONSTANTS.get("spread_comp_table") or {}


def label(preset_id):
    return PRESETS[preset_id]["label"]
