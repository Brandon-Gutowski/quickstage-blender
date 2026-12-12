# SPDX-License-Identifier: GPL-3.0-or-later
"""Procedural node trees: softbox (area light), gobo card, cyclorama. No images."""

import math

PARAMS_FRAME = "QS_Params"
SOFTBOX_MARKER = "QS_Softbox_Out"
GOBO_MARKER = "QS_Gobo_Out"


def _value(nt, frame, name, value, loc):
    n = nt.nodes.new("ShaderNodeValue")
    n.name = n.label = name
    n.outputs[0].default_value = value
    n.parent = frame
    n.location = loc
    return n


def _math(nt, op, a=None, b=None, c=None, loc=(0, 0)):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.location = loc
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if hasattr(v, "is_output"):
            nt.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n.outputs[0]


def _smooth(nt, x, from_min, from_max, to_min=0.0, to_max=1.0, loc=(0, 0)):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.data_type = "FLOAT"
    n.interpolation_type = "SMOOTHSTEP"
    n.clamp = True
    n.location = loc
    for i, v in enumerate((x, from_min, from_max, to_min, to_max)):
        if hasattr(v, "is_output"):
            nt.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n.outputs[0]


def set_param(node_tree, name, value):
    node = node_tree.nodes.get(name) if node_tree else None
    if node is not None and abs(node.outputs[0].default_value - value) > 1e-9:
        node.outputs[0].default_value = value


def get_param(node_tree, name):
    return node_tree.nodes[name].outputs[0].default_value


# ---------------------------------------------------------------- softbox

def build_softbox_tree(light):
    """(Re)build the area-light node tree. p = UV mapped to [-1,1]^2.

    Note: in Blender 4.2 Cycles, Texture Coordinate 'Generated' on an area light
    returns local metric coordinates (not 0..1). 'UV' spans 0..1 with +V = local +Y,
    so UV is used, and Mapping Location (-1,-1,0) * Scale (2,2,1) gives [-1,1].
    """
    light.use_nodes = True
    nt = light.node_tree
    nt.nodes.clear()
    frame = nt.nodes.new("NodeFrame")
    frame.name = frame.label = PARAMS_FRAME
    f = _value(nt, frame, "QS_edge_feathering", 0.0, (-1400, 300))
    a = _value(nt, frame, "QS_gradient_rolloff", 0.0, (-1400, 200))
    ang = _value(nt, frame, "QS_gradient_angle_deg", 180.0, (-1400, 100))
    lin = _value(nt, frame, "QS_linear_flag", 0.0, (-1400, 0))
    rad = _value(nt, frame, "QS_radial_flag", 0.0, (-1400, -100))
    kel = _value(nt, frame, "QS_kelvin", 6500.0, (-1400, -200))

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1200, 600)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.vector_type = "POINT"
    mp.inputs["Location"].default_value = (-1.0, -1.0, 0.0)
    mp.inputs["Scale"].default_value = (2.0, 2.0, 1.0)
    mp.location = (-1000, 600)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-800, 600)
    nt.links.new(mp.outputs[0], sep.inputs[0])
    px, py = sep.outputs[0], sep.outputs[1]

    # edge feathering
    m = _math(nt, "MAXIMUM", _math(nt, "ABSOLUTE", px), _math(nt, "ABSOLUTE", py))
    e = _math(nt, "SUBTRACT", 1.0, m)
    w = _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", f.outputs[0], 0.9), 0.001)
    edge = _smooth(nt, e, 0.0, w)

    # linear gradient
    th = _math(nt, "RADIANS", ang.outputs[0])
    dot = _math(nt, "MULTIPLY_ADD", px, _math(nt, "SINE", th), _math(nt, "MULTIPLY", py, _math(nt, "COSINE", th)))
    t = _math(nt, "MULTIPLY_ADD", dot, 0.5, 0.5)
    ts = _smooth(nt, t, 0.0, 1.0)
    # radial gradient
    vl = nt.nodes.new("ShaderNodeVectorMath")
    vl.operation = "LENGTH"
    nt.links.new(mp.outputs[0], vl.inputs[0])
    rs = _smooth(nt, vl.outputs["Value"], 0.0, 1.0)
    g = _math(nt, "MULTIPLY_ADD", lin.outputs[0], ts, _math(nt, "MULTIPLY", rad.outputs[0], rs))
    gm = _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", a.outputs[0], g))
    strength = _math(nt, "MULTIPLY", edge, gm)

    bb = nt.nodes.new("ShaderNodeBlackbody")
    bb.name = "QS_Blackbody"
    nt.links.new(kel.outputs[0], bb.inputs["Temperature"])
    em = nt.nodes.new("ShaderNodeEmission")
    em.location = (200, 300)
    nt.links.new(bb.outputs[0], em.inputs["Color"])
    nt.links.new(strength, em.inputs["Strength"])
    out = nt.nodes.new("ShaderNodeOutputLight")
    out.name = SOFTBOX_MARKER
    out.location = (400, 300)
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return nt


def softbox_tree_ok(light):
    return bool(light.use_nodes and light.node_tree and light.node_tree.nodes.get(SOFTBOX_MARKER))


def write_softbox_params(light, s):
    nt = light.node_tree
    gt = s.gradient_type
    set_param(nt, "QS_edge_feathering", s.edge_feathering)
    set_param(nt, "QS_gradient_rolloff", s.gradient_rolloff)
    set_param(nt, "QS_gradient_angle_deg", s.gradient_angle_deg)
    set_param(nt, "QS_linear_flag", 1.0 if gt == "LINEAR" else 0.0)
    set_param(nt, "QS_radial_flag", 1.0 if gt == "RADIAL" else 0.0)
    set_param(nt, "QS_kelvin", s.kelvin)


# ---------------------------------------------------------------- gobo

PATTERN_FLAGS = {"VENETIAN": "QS_flag_venetian", "MULLIONS": "QS_flag_mullions", "FOLIAGE": "QS_flag_foliage"}


def ensure_gobo_material(bpy):
    mat = bpy.data.materials.get("QS_Gobo_Mat")
    if mat is None:
        mat = bpy.data.materials.new("QS_Gobo_Mat")
    if not (mat.use_nodes and mat.node_tree and mat.node_tree.nodes.get(GOBO_MARKER)):
        build_gobo_tree(mat)
    return mat


def build_gobo_tree(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    frame = nt.nodes.new("NodeFrame")
    frame.name = frame.label = PARAMS_FRAME
    sc = _value(nt, frame, "QS_scale", 9.0, (-1600, 300))
    rot = _value(nt, frame, "QS_rotation_deg", 0.0, (-1600, 200))
    soft = _value(nt, frame, "QS_edge_softness", 0.3, (-1600, 100))
    fv = _value(nt, frame, "QS_flag_venetian", 1.0, (-1600, 0))
    fm = _value(nt, frame, "QS_flag_mullions", 0.0, (-1600, -100))
    ff = _value(nt, frame, "QS_flag_foliage", 0.0, (-1600, -200))

    h = _math(nt, "MULTIPLY_ADD", soft.outputs[0], 0.20, 0.01)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sub = nt.nodes.new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = (0.5, 0.5, 0.0)
    nt.links.new(tc.outputs["UV"], sub.inputs[0])
    cz = nt.nodes.new("ShaderNodeCombineXYZ")
    # clockwise as seen from the light = negative rotation about local Z
    nt.links.new(_math(nt, "RADIANS", _math(nt, "MULTIPLY", rot.outputs[0], -1.0)), cz.inputs["Z"])
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.vector_type = "POINT"
    mp.inputs["Location"].default_value = (0.5, 0.5, 0.0)
    nt.links.new(sub.outputs[0], mp.inputs["Vector"])
    nt.links.new(cz.outputs[0], mp.inputs["Rotation"])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(mp.outputs[0], sep.inputs[0])
    u, v = sep.outputs[0], sep.outputs[1]
    s = sc.outputs[0]

    # Venetian Blinds
    fr = _math(nt, "FRACT", _math(nt, "MULTIPLY", v, s))
    ven = _math(nt, "MULTIPLY", _smooth(nt, fr, 0.0, h),
                _smooth(nt, fr, 0.55, _math(nt, "ADD", h, 0.55), 1.0, 0.0))

    # Window Mullions
    def bar(x):
        fx = _math(nt, "FRACT", _math(nt, "MULTIPLY", x, s))
        d = _math(nt, "MINIMUM", fx, _math(nt, "SUBTRACT", 1.0, fx))
        return _smooth(nt, d, 0.04, _math(nt, "ADD", h, 0.04), 1.0, 0.0)
    mul = _math(nt, "MAXIMUM", bar(u), bar(v))

    # Dappled Foliage
    noise = nt.nodes.new("ShaderNodeTexNoise")
    nt.links.new(mp.outputs[0], noise.inputs["Vector"])
    nt.links.new(s, noise.inputs["Scale"])
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.55
    noise.inputs["Distortion"].default_value = 0.6
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "SMOOTH_F1"
    nt.links.new(mp.outputs[0], vor.inputs["Vector"])
    nt.links.new(_math(nt, "MULTIPLY", s, 1.3), vor.inputs["Scale"])
    n = _math(nt, "MULTIPLY_ADD", noise.outputs["Fac"], 0.6,
              _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1.0, vor.outputs["Distance"]), 0.4))
    fol = _smooth(nt, n, _math(nt, "SUBTRACT", 0.52, h), _math(nt, "ADD", 0.52, h))

    mask = _math(nt, "MULTIPLY_ADD", fv.outputs[0], ven,
                 _math(nt, "MULTIPLY_ADD", fm.outputs[0], mul, _math(nt, "MULTIPLY", ff.outputs[0], fol)))
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    df = nt.nodes.new("ShaderNodeBsdfDiffuse")
    df.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mask, mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(df.outputs[0], mix.inputs[2])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.name = GOBO_MARKER
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return nt


def write_gobo_params(mat, g):
    nt = mat.node_tree
    set_param(nt, "QS_scale", g.scale)
    set_param(nt, "QS_rotation_deg", g.rotation_deg)
    set_param(nt, "QS_edge_softness", g.edge_softness)
    for key, name in PATTERN_FLAGS.items():
        set_param(nt, name, 1.0 if g.pattern == key else 0.0)


# ---------------------------------------------------------------- cyc

def ensure_cyc_material(bpy):
    mat = bpy.data.materials.get("QS_Cyc_Mat")
    if mat is None:
        mat = bpy.data.materials.new("QS_Cyc_Mat")
    mat.use_nodes = True
    nt = mat.node_tree
    if nt.nodes.get("QS_Cyc_BSDF") is None:
        nt.nodes.clear()
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.name = "QS_Cyc_BSDF"
        bsdf.inputs["Specular IOR Level"].default_value = 0.5
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (300, 0)
        nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def write_cyc_params(mat, c):
    bsdf = mat.node_tree.nodes["QS_Cyc_BSDF"]
    col = (c.color[0], c.color[1], c.color[2], 1.0)
    if tuple(bsdf.inputs["Base Color"].default_value) != col:
        bsdf.inputs["Base Color"].default_value = col
    if abs(bsdf.inputs["Roughness"].default_value - c.roughness) > 1e-9:
        bsdf.inputs["Roughness"].default_value = c.roughness
    mat.diffuse_color = col
