# SPDX-License-Identifier: GPL-3.0-or-later
"""Rig objects, Auto-Fit, preset application, sync and QS_-only cleanup."""

import contextlib
import math

import bpy
import bmesh
from mathutils import Vector

from . import presets, rigmath, shaders

COLLECTION_NAME = "QuickStage_Rig"
ROLE_KEY = "qs_role"
OBJECT_NAMES = {
    "key": "QS_Key_Light",
    "fill": "QS_Fill_Light",
    "rim": "QS_Rim_Light",
    "target": "QS_Target",
    "cyc": "QS_Cyc",
    "gobo_card": "QS_Gobo_Card",
}
LIGHT_ROLES = presets.ROLES
GEOMETRY_TYPES = {"MESH", "CURVE", "SURFACE", "META", "FONT", "CURVES", "POINTCLOUD", "VOLUME"}
TRACK_NAME = "QS_TrackTo"
PURGE_COLLECTIONS = ("objects", "lights", "meshes", "materials", "node_groups", "texts", "curves")

_suppress = [0]


@contextlib.contextmanager
def suppress_updates():
    _suppress[0] += 1
    try:
        yield
    finally:
        _suppress[0] -= 1


def updates_suppressed():
    return _suppress[0] > 0


# ------------------------------------------------------------- lookup

def get_collection():
    return bpy.data.collections.get(COLLECTION_NAME)


def get_rig_object(role):
    obj = bpy.data.objects.get(OBJECT_NAMES[role])
    if obj is not None and obj.get(ROLE_KEY) == role:
        return obj
    col = get_collection()
    if col is not None:
        for o in col.objects:
            if o.get(ROLE_KEY) == role:
                return o
    return None


def rig_exists(scene=None):
    col = get_collection()
    return col is not None and all(get_rig_object(r) is not None for r in LIGHT_ROLES)


def rig_objects():
    col = get_collection()
    return list(col.objects) if col else []


def light_settings(qs, role):
    return getattr(qs, role)


# ------------------------------------------------------------- hero bounds

def is_hero_candidate(obj):
    return obj.type in GEOMETRY_TYPES and ROLE_KEY not in obj.keys() and not obj.name.startswith("QS_")


def hero_bounds(objects, depsgraph):
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    count = 0
    for obj in objects:
        ev = obj.evaluated_get(depsgraph)
        mw = ev.matrix_world
        pts = []
        if obj.type == "MESH":
            me = ev.to_mesh()
            try:
                pts = [mw @ v.co for v in me.vertices]
            finally:
                ev.to_mesh_clear()
        if not pts:
            pts = [mw @ Vector(c) for c in ev.bound_box]
        for p in pts:
            for i in range(3):
                lo[i] = min(lo[i], p[i])
                hi[i] = max(hi[i], p[i])
        count += 1
    if count == 0:
        return None
    return tuple(lo), tuple(hi), count


# ------------------------------------------------------------- creation

def ensure_collection(scene):
    col = get_collection()
    if col is None:
        col = bpy.data.collections.new(COLLECTION_NAME)
    if col.name not in scene.collection.children:
        scene.collection.children.link(col)
    return col


def _link_only(obj, col):
    if obj.name not in col.objects:
        col.objects.link(obj)
    for c in list(obj.users_collection):
        if c != col:
            c.objects.unlink(obj)


def _ensure_track(obj, target):
    con = obj.constraints.get(TRACK_NAME)
    if con is None:
        con = obj.constraints.new("TRACK_TO")
        con.name = TRACK_NAME
    if con.target != target:
        con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    con.use_target_z = False


def ensure_target(col):
    obj = get_rig_object("target")
    if obj is None:
        obj = bpy.data.objects.new(OBJECT_NAMES["target"], None)
        obj.empty_display_type = "SPHERE"
        obj[ROLE_KEY] = "target"
    _link_only(obj, col)
    return obj


def ensure_light(role, col, target):
    obj = get_rig_object(role)
    name = OBJECT_NAMES[role]
    if obj is None:
        data = bpy.data.lights.get(name)
        if data is None or data.type != "AREA":
            data = bpy.data.lights.new(name, "AREA")
        obj = bpy.data.objects.new(name, data)
        obj[ROLE_KEY] = role
    data = obj.data
    data.shape = "RECTANGLE"
    data.use_shadow = True
    if hasattr(data, "cycles") and getattr(data.cycles, "is_portal", False):
        data.cycles.is_portal = False
    if not shaders.softbox_tree_ok(data):
        shaders.build_softbox_tree(data)
    _link_only(obj, col)
    _ensure_track(obj, target)
    return obj


def _unit_quad_mesh(name):
    me = bpy.data.meshes.get(name)
    if me is not None and len(me.vertices) == 4 and me.uv_layers:
        return me
    if me is None:
        me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    vs = [bm.verts.new(co) for co in ((-0.5, -0.5, 0), (0.5, -0.5, 0), (0.5, 0.5, 0), (-0.5, 0.5, 0))]
    face = bm.faces.new(vs)
    uv = bm.loops.layers.uv.new("UVMap")
    for loop, co in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = co
    bm.to_mesh(me)
    bm.free()
    return me


def ensure_gobo_card(col, target):
    obj = get_rig_object("gobo_card")
    if obj is None:
        me = _unit_quad_mesh("QS_Gobo_Card_Mesh")
        obj = bpy.data.objects.new(OBJECT_NAMES["gobo_card"], me)
        obj[ROLE_KEY] = "gobo_card"
    me = obj.data
    mat = shaders.ensure_gobo_material(bpy)
    if mat.name not in me.materials:
        me.materials.clear()
        me.materials.append(mat)
    obj.visible_camera = False
    obj.visible_diffuse = False
    obj.visible_glossy = False
    obj.visible_transmission = False
    obj.visible_volume_scatter = False
    obj.visible_shadow = True
    obj.display_type = "WIRE"
    obj.hide_select = True
    _link_only(obj, col)
    _ensure_track(obj, target)
    return obj


def build_cyc_geometry(me, center, floor_z, R):
    prof = rigmath.cyc_profile(center[1], floor_z, R, 16)
    x0, x1 = rigmath.cyc_x_extent(center[0], R)
    bm = bmesh.new()
    left = [bm.verts.new((x0, y, z)) for y, z in prof]
    right = [bm.verts.new((x1, y, z)) for y, z in prof]
    for i in range(len(prof) - 1):
        f = bm.faces.new((left[i], right[i], right[i + 1], left[i + 1]))
        f.smooth = True
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.update()


def ensure_cyc(col):
    obj = get_rig_object("cyc")
    if obj is None:
        me = bpy.data.meshes.get("QS_Cyc_Mesh") or bpy.data.meshes.new("QS_Cyc_Mesh")
        obj = bpy.data.objects.new(OBJECT_NAMES["cyc"], me)
        obj[ROLE_KEY] = "cyc"
    mat = shaders.ensure_cyc_material(bpy)
    if mat.name not in obj.data.materials:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    _link_only(obj, col)
    return obj


# ------------------------------------------------------------- presets

def write_preset_values(qs, preset_id):
    p = presets.PRESETS[preset_id]
    with suppress_updates():
        for role in LIGHT_ROLES:
            src = p["lights"][role]
            s = light_settings(qs, role)
            s.mute = not src["enabled"]
            s.azimuth_deg = src["azimuth_deg"]
            s.elevation_deg = src["elevation_deg"]
            s.distance_mult = src["distance_mult"]
            s.size_mult = src["size_mult"]
            s.size_x_mult = src["size_x_mult"]
            s.size_y_mult = src["size_y_mult"]
            s.intensity_ratio = src["intensity_ratio"]
            s.kelvin = src["kelvin"]
            s.spread_deg = src["spread_deg"]
            s.edge_feathering = src["edge_feathering"]
            gt = src["gradient_type"]
            if gt == "NONE":
                s.gradient_type = "LINEAR"
                s.gradient_rolloff = 0.0
            else:
                s.gradient_type = gt
                s.gradient_rolloff = src["gradient_rolloff"]
            if src["gradient_angle_deg"] is not None:
                s.gradient_angle_deg = src["gradient_angle_deg"]
        g = p["gobo"]
        qs.gobo.enabled = g["enabled"]
        qs.gobo.pattern = {"Venetian Blinds": "VENETIAN", "Window Mullions": "MULLIONS",
                           "Dappled Foliage": "FOLIAGE"}[g["pattern"]]
        qs.gobo.scale = g["scale"]
        qs.gobo.rotation_deg = g["rotation_deg"]
        qs.gobo.edge_softness = g["edge_softness"]
        c = p["cyc"]
        qs.cyc.color = c["color_linear"]
        qs.cyc.roughness = c["roughness"]
        qs.cyc.shadow_catcher = c["shadow_catcher"]
        qs.solo_role = "NONE"
        qs.active_preset = preset_id
        qs.preset_modified = False


def apply_preset(scene, preset_id):
    """Only writes property values, then syncs existing objects. Never creates/deletes."""
    write_preset_values(scene.quickstage, preset_id)
    sync(scene)


# ------------------------------------------------------------- sync

def on_property_edit(scene, mark_modified=True):
    if updates_suppressed():
        return
    qs = scene.quickstage
    if mark_modified and qs.active_preset:
        qs.preset_modified = True
    sync(scene)


def _set(obj, attr, value, tol=1e-7):
    cur = getattr(obj, attr)
    if isinstance(value, float):
        if abs(cur - value) > tol * max(1.0, abs(value)):
            setattr(obj, attr, value)
    elif cur != value:
        setattr(obj, attr, value)


def _set_loc(obj, loc):
    if (Vector(obj.location) - Vector(loc)).length > 1e-7:
        obj.location = loc


def sync(scene):
    """Push scene.quickstage values onto existing rig objects (never creates objects)."""
    qs = scene.quickstage
    if not rig_exists(scene):
        return
    R = qs.hero_radius
    C = tuple(qs.hero_center)
    lims = presets.elevation_limits()
    base = presets.base_watts()
    tgt = get_rig_object("target")
    if tgt is not None:
        _set_loc(tgt, C)
        tgt.empty_display_size = max(R * 0.2, 0.01)
    for role in LIGHT_ROLES:
        obj = get_rig_object(role)
        if obj is None:
            continue
        s = light_settings(qs, role)
        _set_loc(obj, rigmath.light_position(C, R, s.azimuth_deg, s.elevation_deg, s.distance_mult, lims))
        sx, sy = rigmath.light_size(s.size_x_mult, s.size_y_mult, s.size_mult, R)
        d = obj.data
        _set(d, "size", sx)
        _set(d, "size_y", sy)
        mf = rigmath.mute_factor(role, s.mute, qs.solo_role)
        spread = s.spread_deg
        if role == "key":
            spread = rigmath.effective_key_spread(spread, qs.gobo.enabled, presets.gobo_max_spread())
        comp = rigmath.spread_comp(spread, presets.spread_comp_table())
        _set(d, "energy", comp * rigmath.light_energy(base, s.intensity_ratio, s.distance_mult, R, qs.rig_exposure_ev, mf))
        _set(d, "spread", math.radians(spread))
        if shaders.softbox_tree_ok(d):
            shaders.write_softbox_params(d, s)
    card = get_rig_object("gobo_card")
    if card is not None:
        k = qs.key
        dist = rigmath.gobo_card_distance(k.distance_mult, R, presets.gobo_distance_frac())
        dvec = rigmath.direction(k.azimuth_deg, k.elevation_deg, lims)
        _set_loc(card, tuple(C[i] + dist * dvec[i] for i in range(3)))
        w, h = rigmath.gobo_card_size(k.size_x_mult, k.size_y_mult, k.size_mult, R)
        if (Vector(card.scale) - Vector((w, h, 1.0))).length > 1e-7:
            card.scale = (w, h, 1.0)
        hidden = not qs.gobo.enabled
        _set(card, "hide_render", hidden)
        _set(card, "hide_viewport", hidden)
        mat = card.data.materials[0] if card.data.materials else None
        if mat is not None and mat.node_tree:
            shaders.write_gobo_params(mat, qs.gobo)
    cyc = get_rig_object("cyc")
    if cyc is not None:
        _set(cyc, "is_shadow_catcher", bool(qs.cyc.shadow_catcher))
        _set(cyc, "hide_render", not qs.cyc.visible)
        mat = cyc.data.materials[0] if cyc.data.materials else None
        if mat is not None:
            shaders.write_cyc_params(mat, qs.cyc)


# ------------------------------------------------------------- operators' core

def auto_fit(context):
    """Returns (ok, message). Idempotent: creates only missing objects."""
    scene = context.scene
    qs = scene.quickstage
    heroes = [o for o in context.selected_objects if is_hero_candidate(o)]
    if not heroes:
        return False, "Select at least one mesh hero object"
    depsgraph = context.evaluated_depsgraph_get()
    b = hero_bounds(heroes, depsgraph)
    if b is None:
        return False, "Select at least one mesh hero object"
    lo, hi, count = b
    R = rigmath.hero_radius(lo, hi, presets.r_min())
    C = rigmath.bbox_center(lo, hi)
    with suppress_updates():
        if abs(qs.hero_radius - R) > 1e-9:
            qs.hero_radius = R
        if (Vector(qs.hero_center) - Vector(C)).length > 1e-9:
            qs.hero_center = C
        if abs(qs.floor_z - lo[2]) > 1e-9:
            qs.floor_z = lo[2]
        if qs.hero_count != count:
            qs.hero_count = count
    if not qs.active_preset or qs.active_preset not in presets.PRESETS:
        write_preset_values(qs, presets.DEFAULT_PRESET)
    with suppress_updates():
        for role in LIGHT_ROLES:
            s = light_settings(qs, role)
            if s.distance_mult < rigmath.AUTO_FIT_MIN_DISTANCE_MULT:
                s.distance_mult = rigmath.AUTO_FIT_MIN_DISTANCE_MULT
    col = ensure_collection(scene)
    target = ensure_target(col)
    for role in LIGHT_ROLES:
        ensure_light(role, col, target)
    ensure_gobo_card(col, target)
    cyc = ensure_cyc(col)
    build_cyc_geometry(cyc.data, C, lo[2], R)
    sync(scene)
    return True, "Rig fitted: R = %.3f m" % R


def purge_qs_orphans():
    removed = 0
    while True:
        n = 0
        for attr in PURGE_COLLECTIONS:
            coll = getattr(bpy.data, attr)
            for idb in list(coll):
                if idb.name.startswith("QS_") and idb.users == 0 and not idb.use_fake_user:
                    coll.remove(idb)
                    n += 1
        removed += n
        if n == 0:
            return removed


def clear_rig(scene):
    col = get_collection()
    count = 0
    if col is not None:
        for obj in list(col.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
            count += 1
        bpy.data.collections.remove(col)
    # stray role-tagged QS_ objects outside the collection
    for obj in list(bpy.data.objects):
        if obj.name.startswith("QS_") and obj.get(ROLE_KEY) in OBJECT_NAMES:
            bpy.data.objects.remove(obj, do_unlink=True)
            count += 1
    purged = purge_qs_orphans()
    with suppress_updates():
        scene.quickstage.solo_role = "NONE"
    return count, purged
