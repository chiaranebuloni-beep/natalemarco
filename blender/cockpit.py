# Cockpit in prima persona (moto generica, nessun marchio). Uso:
# Blender -b -P cockpit.py -- <cartella> <W> <H> <colore|tutti>
import bpy, bmesh, sys, math, os, json
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

a = sys.argv[sys.argv.index("--")+1:]
OUT = a[0]; W = int(a[1]); H = int(a[2]); WHICH = a[3] if len(a) > 3 else "rosso"
os.makedirs(OUT, exist_ok=True)

COLORI = {
    "rosso":    ((0.80, 0.015, 0.01), (0.95, 0.95, 0.95)),
    "bianco":   ((0.88, 0.88, 0.86), (0.80, 0.02, 0.02)),
    "nero":     ((0.012, 0.012, 0.014), (0.80, 0.02, 0.02)),
    "blu":      ((0.01, 0.07, 0.55), (0.95, 0.95, 0.95)),
    "arancio":  ((0.95, 0.20, 0.01), (0.02, 0.02, 0.02)),
}

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def mat(name, base, rough=0.3, metal=0.0, coat=0.0, alpha=1.0, emit=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k in ("Coat Weight", "Clearcoat"):
        if k in b.inputs: b.inputs[k].default_value = coat; break
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        try: m.surface_render_method = "BLENDED"
        except Exception: m.blend_method = "BLEND"
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = 1.0
    return m

def smooth(o):
    for p in o.data.polygons: p.use_smooth = True

def put(o, m):
    o.data.materials.clear(); o.data.materials.append(m)

def box(name, loc, size, rot=(0, 0, 0), bevel=0.01, m=None):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.scale = (size[0]/2, size[1]/2, size[2]/2)
    bpy.ops.object.transform_apply(scale=True)
    b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 4
    smooth(o)
    if m: put(o, m)
    return o

def cyl(name, loc, r, d, rot=(0, 0, 0), m=None, seg=48):
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=d, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; smooth(o)
    if m: put(o, m)
    return o

def ell(name, loc, s, m=None, seg=64):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg//2, location=loc)
    o = bpy.context.active_object; o.name = name; o.scale = s
    bpy.ops.object.transform_apply(scale=True); smooth(o)
    if m: put(o, m)
    return o

def tube(name, pts, r, m=None):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"
    cu.bevel_depth = r; cu.bevel_resolution = 8; cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1)
    for p, v in zip(sp.bezier_points, pts):
        p.co = v; p.handle_left_type = p.handle_right_type = "AUTO"
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o)
    if m: o.data.materials.append(m)
    return o

# ---------- materiali ----------
carbon = mat("Carbonio", (0.02, 0.02, 0.022), 0.22, 0.2, 0.9)
black = mat("Nero", (0.012, 0.012, 0.014), 0.35, 0.0, 0.2)
rubber = mat("Gomma", (0.008, 0.008, 0.009), 0.8)
metal = mat("Alluminio", (0.55, 0.56, 0.58), 0.28, 1.0)
darkmetal = mat("Metallo scuro", (0.08, 0.08, 0.09), 0.35, 1.0)
glass = mat("Cupolino", (0.04, 0.05, 0.06), 0.03, 0.0, 0.0, alpha=0.28)
screenm = mat("Schermo", (0.0, 0.0, 0.0), 0.5, emit=(0.0, 0.0, 0.0))
redp = mat("Rosso", (0.9, 0.02, 0.01), 0.3, 0.0, 0.6)
gold = mat("Oro", (0.75, 0.55, 0.12), 0.25, 1.0)

# vernice a due colori sul serbatoio e sulla carena: banda centrale nell'altro colore
paint = bpy.data.materials.new("Vernice"); paint.use_nodes = True
nt = paint.node_tree; nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial"); bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
bs.inputs["Roughness"].default_value = 0.2
for k in ("Coat Weight", "Clearcoat"):
    if k in bs.inputs: bs.inputs[k].default_value = 1.0; break
tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"
st = nt.nodes.new("ShaderNodeMath"); st.operation = "LESS_THAN"; st.inputs[1].default_value = 0.035
mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
c1 = nt.nodes.new("ShaderNodeRGB"); c2 = nt.nodes.new("ShaderNodeRGB")
nt.links.new(tc.outputs["Object"], sep.inputs[0]); nt.links.new(sep.outputs[0], ab.inputs[0])
nt.links.new(ab.outputs[0], st.inputs[0])
nt.links.new(st.outputs[0], mix.inputs[0]); nt.links.new(c1.outputs[0], mix.inputs[6]); nt.links.new(c2.outputs[0], mix.inputs[7])
nt.links.new(mix.outputs[2], bs.inputs["Base Color"]); nt.links.new(bs.outputs[0], out.inputs[0])

def set_color(name):
    base, stripe = COLORI[name]
    c1.outputs[0].default_value = (*base, 1); c2.outputs[0].default_value = (*stripe, 1)

# ---------- moto (avanti = +Y, camera dietro e sopra) ----------
# serbatoio
tank = ell("Serbatoio", (0, -0.30, 0.06), (0.20, 0.40, 0.10), paint)
tank_top = ell("SerbatoioDavanti", (0, 0.02, 0.10), (0.17, 0.22, 0.085), paint)
knee_l = ell("FiancoSx", (-0.17, -0.27, 0.0), (0.07, 0.33, 0.11), carbon)
knee_r = ell("FiancoDx", (0.17, -0.27, 0.0), (0.07, 0.33, 0.11), carbon)
cap = cyl("Tappo", (0, -0.24, 0.158), 0.03, 0.01, m=darkmetal)

# carenatura anteriore + cupolino
cowl = ell("Musetto", (0, 0.34, 0.11), (0.25, 0.30, 0.15), paint)
nose = ell("Muso", (0, 0.58, 0.08), (0.14, 0.18, 0.09), paint)
dashcase = box("Contenitore", (0, 0.16, 0.19), (0.30, 0.22, 0.08), (math.radians(-12), 0, 0), 0.03, black)
# cupolino trasparente fumè (porzione di cilindro)
bm = bmesh.new(); NU, NV = 28, 8
grid = []
for i in range(NU + 1):
    u = i / NU; x = (u - 0.5) * 0.40
    col = []
    for j in range(NV + 1):
        v = j / NV
        y = 0.26 + 0.24 * v - 0.05 * (abs(x) / 0.2) ** 2 + 0.03 * v * v
        z = 0.35 + 0.12 * v - 0.03 * (abs(x) / 0.2) ** 2 * (0.4 + v)
        col.append(bm.verts.new((x, y, z)))
    grid.append(col)
for i in range(NU):
    for j in range(NV):
        bm.faces.new((grid[i][j], grid[i+1][j], grid[i+1][j+1], grid[i][j+1]))
me = bpy.data.meshes.new("Cupolino"); bm.to_mesh(me); bm.free()
screen_o = bpy.data.objects.new("Cupolino", me); sc.collection.objects.link(screen_o)
sol = screen_o.modifiers.new("s", "SOLIDIFY"); sol.thickness = 0.004
for p in me.polygons: p.use_smooth = True
screen_o.data.materials.append(glass)
# bordo del cupolino
edge = tube("BordoCupolino", [Vector((x, 0.26, 0.35 - 0.03 * (abs(x) / 0.2) ** 2 * 0.4)) for x in (-0.2, -0.1, 0, 0.1, 0.2)], 0.006, black)

# cruscotto TFT
bezel = box("Cornice", (0, 0.125, 0.245), (0.25, 0.016, 0.14), (math.radians(-28), 0, 0), 0.012, black)
scr = box("Display", (0, 0.1135, 0.2415), (0.225, 0.003, 0.118), (math.radians(-28), 0, 0), 0.004, screenm)
for sx in (-1, 1):
    box("PulsanteDash", (sx * 0.15, 0.125, 0.19), (0.02, 0.02, 0.012), (math.radians(-28), 0, 0), 0.004, darkmetal)

# piastra forcella + steli
clamp = box("Piastra", (0, 0.03, 0.165), (0.32, 0.12, 0.035), (0, 0, 0), 0.015, darkmetal)
steer = cyl("Cannotto", (0, 0.03, 0.19), 0.04, 0.03, m=metal)
for sx in (-1, 1):
    cyl("StelaForcella", (sx * 0.16, 0.05, 0.12), 0.027, 0.3, m=metal)
    cyl("Tappo forcella", (sx * 0.16, 0.05, 0.195), 0.026, 0.02, m=gold)
    # manubrio semi-manubri (clip-on)
    tube("Semimanubrio" + str(sx), [Vector((sx * 0.13, 0.04, 0.17)), Vector((sx * 0.20, 0.01, 0.16)), Vector((sx * 0.29, -0.05, 0.135)), Vector((sx * 0.35, -0.11, 0.11))], 0.011, metal)
    cyl("Manopola" + str(sx), (sx * 0.40, -0.14, 0.105), 0.0195, 0.12, (math.radians(90), 0, math.radians(sx * 22)), rubber)
    # leva freno / frizione
    tube("Leva" + str(sx), [Vector((sx * 0.31, -0.07, 0.14)), Vector((sx * 0.35, 0.05, 0.12)), Vector((sx * 0.355, 0.15, 0.10))], 0.0055, darkmetal)
    # blocchetti comandi
    box("Blocchetto" + str(sx), (sx * 0.27, -0.045, 0.16), (0.075, 0.065, 0.032), (0, 0, math.radians(sx * 10)), 0.01, black)
    for k in range(2):
        cyl("Tasto" + str(sx) + str(k), (sx * (0.255 + 0.025 * k), -0.05, 0.181), 0.008, 0.008, m=redp if k else metal, seg=24)
    # serbatoio liquido freni
    cyl("VascaFreno" + str(sx), (sx * 0.20, 0.0, 0.19), 0.026, 0.045, m=carbon, seg=40)
    cyl("TappoVasca" + str(sx), (sx * 0.20, 0.0, 0.2155), 0.0245, 0.007, m=gold, seg=40)
    # specchietti
    tube("SteloSpecchio" + str(sx), [Vector((sx * 0.21, 0.26, 0.20)), Vector((sx * 0.27, 0.28, 0.27)), Vector((sx * 0.29, 0.29, 0.31))], 0.0065, black)
    ell("Specchio" + str(sx), (sx * 0.295, 0.295, 0.33), (0.05, 0.011, 0.036), carbon)
    ell("Vetro" + str(sx), (sx * 0.295, 0.285, 0.33), (0.043, 0.004, 0.030), mat("Vetro" + str(sx), (0.45, 0.5, 0.55), 0.02, 1.0))

# ---------- scena ----------
sc.render.resolution_x = W; sc.render.resolution_y = H
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
try: sc.render.engine = "BLENDER_EEVEE"
except Exception: sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.view_settings.view_transform = "Standard"
try: sc.eevee.use_raytracing = True
except Exception: pass
# cielo: gradiente chiaro in alto, scuro in basso per i riflessi
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
wn = w.node_tree; bgn = wn.nodes["Background"]
tcw = wn.nodes.new("ShaderNodeTexCoord"); sepw = wn.nodes.new("ShaderNodeSeparateXYZ")
ramp = wn.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.42; ramp.color_ramp.elements[0].color = (0.02, 0.02, 0.025, 1)
ramp.color_ramp.elements[1].position = 0.62; ramp.color_ramp.elements[1].color = (0.9, 0.93, 1.0, 1)
mr = wn.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = -1; mr.inputs[2].default_value = 1
wn.links.new(tcw.outputs["Generated"], sepw.inputs[0])
nrm = wn.nodes.new("ShaderNodeTexCoord")
wn.links.new(nrm.outputs["Window"], sepw.inputs[0]) if False else None
wn.links.new(tcw.outputs["Generated"], sepw.inputs[0])
wn.links.new(sepw.outputs[2], ramp.inputs[0]); wn.links.new(ramp.outputs[0], bgn.inputs[0]); bgn.inputs[1].default_value = 0.55

def area(name, loc, energy, size, color=(1, 1, 1), target=(0, 0, 0.15)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    l = bpy.context.active_object; l.name = name; l.data.energy = energy; l.data.size = size; l.data.color = color
    l.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
area("Sole", (-1.2, -0.8, 2.2), 110, 1.6, (1, 0.97, 0.92))
area("Cielo", (0.4, 0.2, 2.6), 60, 2.4, (0.85, 0.92, 1.0))
area("Riempi", (1.4, -1.0, 0.6), 25, 1.6, (0.9, 0.95, 1.0))

cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 19; cam_d.sensor_fit = "HORIZONTAL"; cam_d.sensor_width = 36
cam = bpy.data.objects.new("Cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0, -0.42, 0.50)
cam.rotation_euler = (Vector((0, 0.60, 0.07)) - cam.location).to_track_quat("-Z", "Y").to_euler()

# angoli dello schermo in coordinate immagine (0-1) per posizionare il testo del cruscotto
def screen_quad():
    d = scr.data; res = []
    mw = scr.matrix_world
    xs = [v.co for v in d.vertices]
    mnx = min(v.x for v in xs); mxx = max(v.x for v in xs)
    mny = min(v.y for v in xs); mxy = max(v.y for v in xs)
    mnz = min(v.z for v in xs); mxz = max(v.z for v in xs)
    # faccia verso la camera: y minimo locale
    for (x, z) in ((mnx, mxz), (mxx, mxz), (mxx, mnz), (mnx, mnz)):
        p = world_to_camera_view(sc, cam, mw @ Vector((x, mny, z)))
        res.append([round(p.x, 4), round(1 - p.y, 4)])
    return res

names = list(COLORI) if WHICH == "tutti" else [WHICH]
for n in names:
    set_color(n)
    sc.render.filepath = os.path.join(OUT, "cockpit-%s.png" % n)
    bpy.ops.render.render(write_still=True)
bpy.context.view_layer.update()
json.dump({"schermo": screen_quad()}, open(os.path.join(OUT, "schermo.json"), "w"))
print("FINITO", screen_quad())
