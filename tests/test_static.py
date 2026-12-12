"""Static/unit tests (no Blender needed): python3 -m pytest tests/ -q"""
import ast, json, math, os, sys, tomllib, zipfile, glob, importlib.util
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "quickstage")
DESIGN = "/workspace/quickstage-design/presets.json"
IMG_EXT = (".png", ".jpg", ".jpeg", ".exr", ".hdr", ".tif", ".tiff", ".bmp", ".tga", ".webp", ".gif", ".psd")


def _load(name):
    spec = importlib.util.spec_from_file_location("qs_" + name, os.path.join(PKG, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


rm = _load("rigmath")
pr = _load("presets")


def test_manifest():
    with open(os.path.join(PKG, "blender_manifest.toml"), "rb") as fh:
        m = tomllib.load(fh)
    assert m["schema_version"] == "1.0.0" and m["type"] == "add-on"
    assert m["blender_version_min"] == "4.2.0" and m["license"] == ["SPDX:GPL-3.0-or-later"]
    for k in ("id", "version", "name", "tagline", "maintainer", "tags", "platforms"):
        assert m[k]
    assert len(m["tagline"]) <= 64 and not m["tagline"].endswith((".", "!"))


def test_relative_imports_and_syntax():
    for f in glob.glob(os.path.join(PKG, "*.py")):
        tree = ast.parse(open(f).read(), f)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in ("quickstage",):
                pytest.fail("absolute self-import in " + f)
            if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module in (
                    "presets", "rig", "rigmath", "shaders", "properties", "operators", "ui"):
                pytest.fail("non-relative sibling import in " + f)


def test_no_timers_or_modal():
    for f in glob.glob(os.path.join(PKG, "*.py")):
        s = open(f).read()
        assert "bpy.app.timers" not in s and "modal(" not in s and "modal_handler_add" not in s


def test_zero_images_source_and_zip():
    for dp, _, fs in os.walk(PKG):
        assert not [f for f in fs if f.lower().endswith(IMG_EXT)]
    zips = glob.glob(os.path.join(ROOT, "release", "*.zip"))
    assert len(zips) == 1
    names = zipfile.ZipFile(zips[0]).namelist()
    assert "blender_manifest.toml" in names and "__init__.py" in names and "presets.json" in names
    assert not [n for n in names if n.lower().endswith(IMG_EXT) or "__pycache__" in n or n.startswith("tests")]


def test_presets_match_design():
    design = json.load(open(DESIGN))
    assert pr.PRESET_ORDER == tuple(p["id"] for p in design["presets"])
    assert len(pr.PRESET_ORDER) == 6 and pr.DEFAULT_PRESET == "clean_commercial"
    for p in design["presets"]:
        ours = pr.PRESETS[p["id"]]
        assert ours["lights"] == p["lights"] and ours["gobo"] == p["gobo"] and ours["cyc"] == p["cyc"]
    for k, v in design["constants"].items():
        if k not in ("base_watts_per_m2", "base_watts_note"):
            assert pr.CONSTANTS[k] == v


def test_cyc_linear_matches_hex():
    for p in pr.PRESETS.values():
        lin = rm.hex_to_linear(p["cyc"]["color_hex"])
        assert all(abs(a - b) < 2e-3 for a, b in zip(lin, p["cyc"]["color_linear"]))
        assert rm.linear_to_hex(p["cyc"]["color_linear"]) == p["cyc"]["color_hex"].upper()


@pytest.mark.parametrize("az,exp", [(0, (0, -1, 0)), (90, (1, 0, 0)), (180, (0, 1, 0)), (-90, (-1, 0, 0))])
def test_positions(az, exp):
    p = rm.light_position((1, 2, 3), 0.5, az, 0, 4.0)
    assert all(abs(a - (c + 2.0 * e)) < 1e-9 for a, c, e in zip(p, (1, 2, 3), exp))


def test_elevation_clamp():
    p = rm.light_position((0, 0, 0), 1, 0, 90, 1)
    assert abs(math.degrees(math.asin(p[2])) - 89) < 1e-9
    p = rm.light_position((0, 0, 0), 1, 0, -45, 1)
    assert abs(math.degrees(math.asin(p[2])) + 10) < 1e-9


def test_radius_and_sizes():
    assert rm.hero_radius((0, 0, 0), (0.01, 0.01, 0.01)) == 0.05
    assert abs(rm.hero_radius((-1, -1, -1), (1, 1, 1)) - math.sqrt(3)) < 1e-12
    assert rm.light_size(2.2, 0.45, 2.0, 0.5) == (2.2, 0.45)


@pytest.mark.parametrize("pid", list(pr.PRESET_ORDER))
def test_power_R_invariance(pid):
    for role in pr.ROLES:
        L = pr.PRESETS[pid]["lights"][role]
        vals = [rm.irradiance_proxy(rm.light_energy(36.95, L["intensity_ratio"], L["distance_mult"], R, 0, 1),
                                    L["distance_mult"], R) for R in (0.06, 0.12, 0.9, 1.5)]
        assert max(vals) - min(vals) < 1e-9 * max(vals)
    assert rm.light_energy(40, 1, 3, 1, 1, 1) == 2 * rm.light_energy(40, 1, 3, 1, 0, 1)


def test_mute_solo():
    assert rm.mute_factor("key", True, "NONE") == 0
    assert rm.mute_factor("key", False, "fill") == 0
    assert rm.mute_factor("fill", False, "fill") == 1
    assert rm.mute_factor("rim", False, "NONE") == 1


def test_gobo_math():
    assert rm.effective_key_spread(160, True) == 60 and rm.effective_key_spread(160, False) == 160
    assert rm.effective_key_spread(35, True) == 35
    assert abs(rm.gobo_card_distance(5.5, 1.0) - 3.3) < 1e-12
    assert rm.gobo_card_distance(2.0, 1.0) == 1.5
    w, h = rm.gobo_card_size(0.7, 0.7, 1, 1)
    assert abs(w - 1.3 * (0.42 + 0.8)) < 1e-12 and w == h
    assert rm.gobo_mullions(0.0, 0.33, 3, 0) == 1.0 and rm.gobo_mullions(0.17, 0.17, 3, 0) == 0.0
    assert rm.gobo_venetian(0, 0.3 / 9, 9, 0) == 1.0 and rm.gobo_venetian(0, 0.8 / 9, 9, 0) == 0.0
    u, v = rm.gobo_rotate_uv(1.0, 0.5, 90)  # clockwise as seen from the light
    assert abs(u - 0.5) < 1e-9 and abs(v - 0.0) < 1e-9


def test_softbox_masks():
    assert rm.softbox_edge_mask(0, 0, 0.45) == 1.0 and rm.softbox_edge_mask(1, 0, 0.45) == 0.0
    # theta 180 -> bottom dimmer (brightest at top)
    assert rm.softbox_gradient(0, 1, "LINEAR", 0.3, 180) == 1.0
    assert abs(rm.softbox_gradient(0, -1, "LINEAR", 0.3, 180) - 0.7) < 1e-9
    assert abs(rm.softbox_gradient(0, 1, "LINEAR", 0.3, 0) - 0.7) < 1e-9
    assert abs(rm.softbox_gradient(1, 0, "LINEAR", 0.3, 90) - 0.7) < 1e-9
    assert rm.softbox_gradient(0, 0, "RADIAL", 0.5, None) == 1.0
    assert rm.softbox_gradient(0, 0.5, "NONE", 0.5, None) == 1.0


def test_spread_comp():
    t = pr.spread_comp_table()
    assert rm.spread_comp(180, t) == 1.0 and rm.spread_comp(35, t) == t["35"]
    assert t["35"] < rm.spread_comp(37, t) < t["40"]


def test_cyc_profile():
    pts = rm.cyc_profile(0, 0, 1)
    assert len(pts) == 19 and pts[0] == (-12, 0) and pts[-1] == (7, 10)
    assert abs(pts[1][0] - 5) < 1e-9 and abs(pts[-2][0] - 7) < 1e-9 and abs(pts[-2][1] - 2) < 1e-9
    assert rm.cyc_x_extent(0, 1) == (-10, 10)
