# Live Blender acceptance checks (spec 3.4 + calibration 1.4). Run with:
#   blender -b --factory-startup --python tests/live_acceptance.py -- <module_name> [samples]
import sys, math, json, os, importlib
import bpy
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MOD = argv[0] if argv else "bl_ext.user_default.quickstage"
SPP = int(argv[1]) if len(argv) > 1 else 128
OUT = "/workspace/quickstage-work/renders"
os.makedirs(OUT, exist_ok=True)
import addon_utils
addon_utils.enable(MOD, default_set=True)
qsmod = importlib.import_module(MOD)
rig = importlib.import_module(MOD + ".rig")
presets = importlib.import_module(MOD + ".presets")
RESULTS = {}
print("BLENDER_VERSION", bpy.app.version_string)


def res(name, ok, **info):
    RESULTS[name] = dict(ok=bool(ok), **info)
    print("RESULT", name, "PASS" if ok else "FAIL", json.dumps(info, default=str))


def reset_scene():
    if rig.rig_exists():
        rig.clear_rig(bpy.context.scene)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for idb in list(coll):
            if idb.users == 0:
                coll.remove(idb)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SPP
    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = False
    sc.render.resolution_x = sc.render.resolution_y = 160
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.exposure = 0.0
    sc.render.film_transparent = False
    if sc.world is None:
        sc.world = bpy.data.worlds.new("World")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    qs = sc.quickstage
    qs.active_preset = ""
    qs.cyc.visible = True
    for role in ("key", "fill", "rim"):
        getattr(qs, role).mute = False
    qs.solo_role = "NONE"
    return sc


def make_hero(radius, name="Hero"):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=48, ring_count=24, location=(0, 0, radius))
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new("Grey18")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    d = nt.nodes.new("ShaderNodeBsdfDiffuse")
    d.inputs["Color"].default_value = (0.18, 0.18, 0.18, 1)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(d.outputs[0], out.inputs[0])
    o.data.materials.append(m)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    return o


def make_camera(radius, offset=(0, -10, 2.0)):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cd)
    sc.collection.objects.link(cam)
    c = Vector((0, 0, radius))
    cam.location = c + Vector(offset) * radius
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    return cam


def render(tag):
    sc = bpy.context.scene
    path = "/tmp/qs_%s.exr" % tag
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    sc.render.image_settings.file_format = "PNG"
    bpy.data.images["Render Result"].save_render(os.path.join(OUT, tag + ".png"), scene=sc)
    return px


def lum(px):
    return 0.2126 * px[..., 0] + 0.7152 * px[..., 1] + 0.0722 * px[..., 2]


def sample(px, cam, point, k=2):
    sc = bpy.context.scene
    co = world_to_camera_view(sc, cam, Vector(point))
    h, w = px.shape[:2]
    x, y = int(co.x * w), int(co.y * h)
    return float(lum(px[y - k:y + k + 1, x - k:x + k + 1]).mean())


def key_point(radius):
    qs = bpy.context.scene.quickstage
    d = rig.rigmath.direction(qs.key.azimuth_deg, qs.key.elevation_deg)
    return Vector((0, 0, radius)) + Vector(d) * radius * 0.999


def calib_setup(radius):
    reset_scene()
    make_hero(radius)
    cam = make_camera(radius, (0, -8, 0))
    assert bpy.ops.quickstage.auto_fit() == {"FINISHED"}
    qs = bpy.context.scene.quickstage
    rig.apply_preset(bpy.context.scene, "clean_commercial")
    qs.fill.mute = True
    qs.rim.mute = True
    qs.gobo.enabled = False
    qs.cyc.visible = False
    return cam


# ---------------- 1.4 calibration ----------------
cam = calib_setup(0.5)
v0 = sample(render("calib_r050_base40"), cam, key_point(0.5))
base0 = presets.base_watts()
cal = round(base0 * 0.45 / v0, 2)
presets.CONSTANTS["base_watts_per_m2"] = cal
rig.sync(bpy.context.scene)
v_cal = sample(render("calib_r050"), cam, key_point(0.5))
vals = {}
for r in (0.1, 1.5):
    cam = calib_setup(r)
    vals[r] = sample(render("calib_r%03d" % int(r * 100)), cam, key_point(r))
dev = {r: (vals[r] - v_cal) / v_cal for r in vals}
res("calibration", abs(v_cal - 0.45) < 0.45 * 0.05 and all(abs(d) <= 0.05 for d in dev.values()),
    base_watts_initial=base0, measured_at_40=v0, base_watts_calibrated=cal, value_r0_5=v_cal,
    value_r0_1=vals[0.1], value_r1_5=vals[1.5], deviation=dev)
# spread check (1.4 step 5)
cam = calib_setup(0.5)
qs = bpy.context.scene.quickstage
qs.key.spread_deg = 180
s180 = sample(render("spread180"), cam, key_point(0.5))
qs.key.spread_deg = 35
s35 = sample(render("spread35"), cam, key_point(0.5))
res("spread_check_info", True, on_axis_180=s180, on_axis_35=s35, diff=(s35 - s180) / s180)

# ---------------- check 1: presets x hero sizes ----------------
OBJ_TYPES = ("objects", "lights", "meshes", "materials", "collections", "node_groups")


def counts():
    return {t: len(getattr(bpy.data, t)) for t in OBJ_TYPES}


per = {}
dup_ok = True
for d in (0.12, 1.5):
    r = d / 2
    reset_scene()
    make_hero(r)
    cam = make_camera(r)
    bpy.ops.quickstage.auto_fit()
    before = counts()
    for pid in presets.PRESET_ORDER:
        bpy.ops.quickstage.apply_preset(preset_id=pid)
        if counts() != before:
            dup_ok = False
        px = render("preset_%s_%s" % (pid, str(d).replace(".", "p")))
        per.setdefault(pid, {})[d] = (float(lum(px).mean()), sample(px, cam, key_point(r)))
    bpy.ops.quickstage.auto_fit()
    if counts() != before:
        dup_ok = False
expo = {}
expo_ok = True
for pid, v in per.items():
    dm = (v[1.5][0] - v[0.12][0]) / v[0.12][0]
    dk = (v[1.5][1] - v[0.12][1]) / max(v[0.12][1], 1e-6)
    expo[pid] = dict(frame_mean_012=round(v[0.12][0], 4), frame_mean_15=round(v[1.5][0], 4),
                     d_mean=round(dm, 4), key_px_012=round(v[0.12][1], 4), key_px_15=round(v[1.5][1], 4), d_key=round(dk, 4))
    expo_ok &= abs(dm) <= 0.05 and abs(dk) <= 0.05
res("check1_presets_exposure_and_no_dup", expo_ok and dup_ok, no_duplication=dup_ok, per_preset=expo)

# ---------------- check 2: positions ----------------
reset_scene()
make_hero(0.25)
bpy.ops.quickstage.auto_fit()
sc = bpy.context.scene
qs = sc.quickstage
C = Vector(qs.hero_center)
key = rig.get_rig_object("key")
pos = {}
qs.key.elevation_deg = 0
for az, expect in ((0, (0, -1, 0)), (90, (1, 0, 0)), (180, (0, 1, 0)), (-90, (-1, 0, 0))):
    qs.key.azimuth_deg = az
    bpy.context.view_layer.update()
    dv = (key.matrix_world.translation - C).normalized()
    pos[az] = (tuple(round(x, 4) for x in dv), (dv - Vector(expect)).length < 1e-4)
qs.key.elevation_deg = 90
clamped = qs.key.elevation_deg
bpy.context.view_layer.update()
el_real = math.degrees(math.asin((key.matrix_world.translation - C).normalized().z))
# Track To aims -Z at target
aim = (key.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
aim_ok = (aim - (C - key.matrix_world.translation).normalized()).length < 1e-3
res("check2_positions", all(p[1] for p in pos.values()) and abs(clamped - 89) < 1e-6 and abs(el_real - 89) < 1e-3 and aim_ok,
    dirs=pos, elevation_after_setting_90=clamped, measured_elevation=el_real, track_to_aims_at_target=aim_ok)

# ---------------- check 3: idempotent Auto-Fit, Clear Rig ----------------
reset_scene()
user_mat = bpy.data.materials.new("UserOrphanMat")
user_mesh = bpy.data.meshes.new("UserOrphanMesh")
ul = bpy.data.objects.new("UserLight", bpy.data.lights.new("UserLightData", "POINT"))
bpy.context.scene.collection.objects.link(ul)
hero = make_hero(0.3)


def snapshot():
    bpy.context.view_layer.update()
    snap = {"counts": counts(), "names": sorted(o.name for o in bpy.data.objects)}
    for o in rig.rig_objects():
        e = dict(m=[round(x, 6) for row in o.matrix_world for x in row], c=len(o.constraints),
                 hr=o.hide_render, hv=o.hide_viewport, cols=[c.name for c in o.users_collection])
        if o.type == "LIGHT":
            e.update(en=round(o.data.energy, 6), sz=(round(o.data.size, 6), round(o.data.size_y, 6)),
                     sp=round(o.data.spread, 6), nodes=len(o.data.node_tree.nodes))
        if o.type == "MESH":
            e.update(v=len(o.data.vertices), vs=round(sum(v.co.length for v in o.data.vertices), 6),
                     mats=[m.name for m in o.data.materials])
        snap[o.name] = e
    snap["sel"] = sorted(o.name for o in bpy.context.selected_objects)
    return snap


bpy.ops.quickstage.auto_fit()
s1 = snapshot()
bpy.ops.quickstage.auto_fit()
s2 = snapshot()
rig_count = len(rig.rig_objects())
bpy.ops.quickstage.clear_rig("EXEC_DEFAULT")
leftover = []
for attr in dir(bpy.data):
    coll = getattr(bpy.data, attr, None)
    if isinstance(coll, bpy.types.bpy_prop_collection):
        try:
            leftover += [attr + ":" + i.name for i in coll if getattr(i, "name", "").startswith(("QS_", "QuickStage"))]
        except Exception:
            pass
user_ok = all(n in bpy.data.materials for n in ("UserOrphanMat", "Grey18")) and "UserOrphanMesh" in bpy.data.meshes \
    and "UserLight" in bpy.data.objects and "Hero" in bpy.data.objects
res("check3_idempotent_and_clear", s1 == s2 and not leftover and user_ok, autofit_twice_identical=(s1 == s2),
    rig_objects=rig_count, qs_leftovers=leftover, user_data_preserved=user_ok)

# ---------------- check 4: sunlit window gobo ----------------
reset_scene()
hero = make_hero(0.25)
cam = make_camera(0.25, (0, -9, 9))
bpy.ops.quickstage.auto_fit()
bpy.ops.quickstage.apply_preset(preset_id="sunlit_window")
qs = bpy.context.scene.quickstage
key = rig.get_rig_object("key")
card = rig.get_rig_object("gobo_card")
spread_on = math.degrees(key.data.spread)
qs.solo_role = "key"
on = render("sunlit_gobo_on")
qs.gobo.enabled = False
off = render("sunlit_gobo_off")
card_hidden = card.hide_render and card.hide_viewport
qs.solo_role = "NONE"
render("sunlit_full_gobo_on_preset") if False else None
lo, lf = lum(on), lum(off)
mask = lf > np.percentile(lf, 60)
ratio = lo[mask] / lf[mask]
shadow_frac = float((ratio < 0.5).mean())
lit_frac = float((ratio > 0.85).mean())
mid_frac = float(((ratio >= 0.35) & (ratio <= 0.85)).mean())
# spread cap + restore
qs.key.spread_deg = 160
qs.gobo.enabled = True
cap = math.degrees(key.data.spread)
qs.gobo.enabled = False
restored = math.degrees(key.data.spread)
qs.gobo.enabled = True
bpy.ops.quickstage.reset_preset()
render("sunlit_window_full")
res("check4_sunlit_gobo", shadow_frac > 0.08 and lit_frac > 0.3 and card_hidden and abs(cap - 60) < 1e-3 and abs(restored - 160) < 1e-3
    and abs(spread_on - 35) < 1e-3,
    key_spread_preset=spread_on, mullion_shadow_fraction=shadow_frac, fully_lit_fraction=lit_frac,
    penumbra_fraction=mid_frac, card_hidden_when_off=card_hidden, spread_with_gobo_at_160=cap, spread_restored=restored)

# ---------------- check 5: high-key shadow catcher alpha ----------------
reset_scene()
hero = make_hero(0.25)
cam = make_camera(0.25, (0, -9, 3))
bpy.ops.quickstage.auto_fit()
bpy.ops.quickstage.apply_preset(preset_id="high_key_packshot")
sc = bpy.context.scene
cyc = rig.get_rig_object("cyc")
bpy.ops.quickstage.enable_film_transparent()
px = render("highkey_alpha")
a = px[..., 3]
# hero mask: project sphere silhouette roughly via its bbox in camera space
co = [world_to_camera_view(sc, cam, hero.matrix_world @ Vector(c)) for c in hero.bound_box]
h, w = a.shape
xs = [c.x * w for c in co]; ys = [c.y * h for c in co]
hm = np.zeros_like(a, dtype=bool)
hm[int(min(ys)) - 1:int(max(ys)) + 2, int(min(xs)) - 1:int(max(xs)) + 2] = True
floor_a = a[~hm]
floor_rgb = px[..., :3][~hm]
res("check5_highkey_alpha", cyc.is_shadow_catcher and sc.render.film_transparent and floor_a.max() > 0.05
    and np.median(floor_a) < 0.02 and float(a[hm].max()) > 0.99,
    shadow_catcher=cyc.is_shadow_catcher, film_transparent=sc.render.film_transparent,
    floor_alpha_max=float(floor_a.max()), floor_alpha_median=float(np.median(floor_a)),
    floor_alpha_p99=float(np.percentile(floor_a, 99)), floor_rgb_max=float(floor_rgb.max()), hero_alpha_max=float(a[hm].max()))

with open("/workspace/quickstage-work/live_results_%s.json" % bpy.app.version_string, "w") as fh:
    json.dump(RESULTS, fh, indent=2, default=str)
print("ALLDONE", all(v["ok"] for v in RESULTS.values()))
