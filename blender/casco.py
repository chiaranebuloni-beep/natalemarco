# Casco MotoGP rosso/bianco, giro completo. Uso:
# Blender -b -P casco.py -- <cartella_uscita> <n_frame> <larghezza> <altezza> [anteprima]
import bpy, bmesh, sys, math, os
from mathutils import Vector

a = sys.argv[sys.argv.index("--")+1:]
OUT = a[0]; NF = int(a[1]); W = int(a[2]); H = int(a[3]); PREV = len(a) > 4
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------- guscio ----------
def f(x, y, z):
    x *= 1.30; y *= 0.84; z *= 0.96
    if z < 0 and x < 0:
        x *= 1 - 0.30 * min(1, -z / 0.7)
    # mento: parte bassa davanti si allunga e scende
    if z < 0.12 and x > 0:
        k = min(1, (0.12 - z) / 0.85) * min(1, x / 0.7)
        x += 0.42 * k; z -= 0.14 * k
    # nuca
    if x < -0.2:
        k = min(1, (-0.2 - x) / 0.9)
        z += 0.05 * k; y *= 1 - 0.10 * k
    # cupola leggermente rialzata dietro
    if z > 0.4:
        z += 0.10 * (z - 0.4) * (1 if x < 0.3 else 0.3)
    # base piatta
    if z < -0.70:
        z = -0.70 - (-0.70 - z) * 0.15
    return Vector((x, y, z))

bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=192, v_segments=112, radius=1.0)
for v in bm.verts:
    v.co = f(*v.co)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
mesh = bpy.data.meshes.new("shell"); bm.to_mesh(mesh); bm.free()
shell = bpy.data.objects.new("Guscio", mesh); sc.collection.objects.link(shell)
for p in mesh.polygons: p.use_smooth = True

# ---------- visiera: fascia parametrica liscia sulla stessa forma ----------
def band(pad_deg, off, nu=120, nv=30):
    pad = math.radians(pad_deg)
    pts = []
    def sph(phi, th):
        return Vector((math.cos(th) * math.cos(phi), math.cos(th) * math.sin(phi), math.sin(th)))
    def lim(phi):
        t = abs(phi) / math.radians(60)
        lo = math.radians(-12 + 11 * t ** 2.2)
        hi = math.radians(27 - 9 * t ** 3.0)
        return lo - pad, hi + pad
    bmv = bmesh.new()
    grid = []
    for i in range(nu + 1):
        phi = math.radians(-60 - pad_deg + (120 + 2 * pad_deg) * i / nu)
        lo, hi = lim(max(-math.radians(60), min(math.radians(60), phi)))
        col = []
        for j in range(nv + 1):
            th = lo + (hi - lo) * j / nv
            P = f(*sph(phi, th))
            e = 0.002
            Pu = f(*sph(phi + e, th)); Pv = f(*sph(phi, th + e))
            n = (Pu - P).cross(Pv - P).normalized()
            if n.dot(P) < 0: n = -n
            col.append(bmv.verts.new(P + n * off))
        grid.append(col)
    for i in range(nu):
        for j in range(nv):
            bmv.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
    bmesh.ops.recalc_face_normals(bmv, faces=bmv.faces)
    me = bpy.data.meshes.new("b"); bmv.to_mesh(me); bmv.free()
    for p in me.polygons: p.use_smooth = True
    return me
vm = band(0, 0.035); visor = bpy.data.objects.new("Visiera", vm); sc.collection.objects.link(visor)
sol = visor.modifiers.new("s", "SOLIDIFY"); sol.thickness = 0.014
fm = band(5.5, 0.014); frame = bpy.data.objects.new("Cornice", fm); sc.collection.objects.link(frame)

# ---------- dettagli ----------
def box(name, loc, scale, rot=(0, 0, 0), bevel=0.02):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 3
    for p in o.data.polygons: p.use_smooth = True
    return o
spoiler = box("Alettone", (-1.13, 0, 0.40), (0.20, 0.30, 0.05), (0, math.radians(-26), 0), 0.04)
spoiler2 = box("AlettoneS", (-1.04, 0, 0.30), (0.10, 0.05, 0.12), (0, math.radians(-18), 0), 0.02)
vent_top = box("PresaTop", (0.30, 0, 0.99), (0.15, 0.20, 0.028), (0, math.radians(-14), 0), 0.02)
chin = box("PresaMento", (1.18, 0, -0.50), (0.05, 0.20, 0.035), (0, math.radians(-40), 0), 0.012)
gum = box("Gommino", (0.0, 0, -0.74), (0.001, 0.001, 0.001))  # segnaposto (non usato)
bpy.data.objects.remove(gum, do_unlink=True)
gum = None

# ---------- materiali ----------
def mat(name, base, rough=0.2, metal=0.0, coat=0.0, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = base
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k in ("Coat Weight", "Clearcoat"):
        if k in b.inputs: b.inputs[k].default_value = coat; break
    for k in ("Coat Roughness", "Clearcoat Roughness"):
        if k in b.inputs: b.inputs[k].default_value = 0.03; break
    return m

# vernice a due colori con mask procedurale (coordinate oggetto)
paint = bpy.data.materials.new("Vernice"); paint.use_nodes = True
nt = paint.node_tree; nt.nodes.clear()
N = nt.nodes; L = nt.links
tc = N.new("ShaderNodeTexCoord")
sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
def m_(op, a1=None, a2=None):
    n = N.new("ShaderNodeMath"); n.operation = op
    if a1 is not None: n.inputs[1].default_value = a1
    if a2 is not None: n.inputs[2].default_value = a2
    return n
# banda bianca: |y| < 0.16 + 0.22*z  (si allarga verso la cima), ondulata
absy = m_("ABSOLUTE"); L.new(sep.outputs["Y"], absy.inputs[0])
zs = m_("MULTIPLY_ADD", 0.26, 0.17); L.new(sep.outputs["Z"], zs.inputs[0])
wave = m_("SINE"); xw = m_("MULTIPLY", 4.0); L.new(sep.outputs["X"], xw.inputs[0]); L.new(xw.outputs[0], wave.inputs[0])
ww = m_("MULTIPLY", 0.03); L.new(wave.outputs[0], ww.inputs[0])
w = m_("ADD"); L.new(zs.outputs[0], w.inputs[0]); L.new(ww.outputs[0], w.inputs[1])
d = m_("SUBTRACT"); L.new(w.outputs[0], d.inputs[0]); L.new(absy.outputs[0], d.inputs[1])
sm = N.new("ShaderNodeMapRange")
sm.inputs[1].default_value = -0.008; sm.inputs[2].default_value = 0.008
sm.inputs[3].default_value = 0.0; sm.inputs[4].default_value = 1.0
L.new(d.outputs[0], sm.inputs[0])
# mento bianco davanti-basso (z < -0.28 + 0.15*x curva)
chn = N.new("ShaderNodeMapRange"); chn.inputs[1].default_value = -0.28; chn.inputs[2].default_value = -0.30
chn.inputs[3].default_value = 0.0; chn.inputs[4].default_value = 1.0
L.new(sep.outputs["Z"], chn.inputs[0])
mx = m_("MAXIMUM"); L.new(sm.outputs[0], mx.inputs[0]); L.new(chn.outputs[0], mx.inputs[1])
mixc = N.new("ShaderNodeMix"); mixc.data_type = "RGBA"
mixc.inputs[6].default_value = (0.62, 0.01, 0.005, 1)
mixc.inputs[7].default_value = (0.92, 0.92, 0.9, 1)
L.new(mx.outputs[0], mixc.inputs[0])
# base nera (gommino) z < -0.66
blk = N.new("ShaderNodeMapRange"); blk.inputs[1].default_value = -0.64; blk.inputs[2].default_value = -0.68
blk.inputs[3].default_value = 0.0; blk.inputs[4].default_value = 1.0
L.new(sep.outputs["Z"], blk.inputs[0])
mix2 = N.new("ShaderNodeMix"); mix2.data_type = "RGBA"
L.new(blk.outputs[0], mix2.inputs[0]); L.new(mixc.outputs[2], mix2.inputs[6]); mix2.inputs[7].default_value = (0.01, 0.01, 0.012, 1)
bsdf = N.new("ShaderNodeBsdfPrincipled")
bsdf.inputs["Roughness"].default_value = 0.12
for k in ("Coat Weight", "Clearcoat"):
    if k in bsdf.inputs: bsdf.inputs[k].default_value = 1.0; break
for k in ("Coat Roughness", "Clearcoat Roughness"):
    if k in bsdf.inputs: bsdf.inputs[k].default_value = 0.02; break
L.new(mix2.outputs[2], bsdf.inputs["Base Color"])
outn = N.new("ShaderNodeOutputMaterial"); L.new(bsdf.outputs[0], outn.inputs[0])

black = mat("Nero", (0.01, 0.01, 0.012, 1), 0.35, 0.0, 0.2)
rub = mat("Gomma", (0.02, 0.02, 0.02, 1), 0.7)
glass = bpy.data.materials.new("Vetro"); glass.use_nodes = True
gb = glass.node_tree.nodes["Principled BSDF"]
gb.inputs["Base Color"].default_value = (0.004, 0.004, 0.006, 1)
gb.inputs["Roughness"].default_value = 0.03; gb.inputs["Metallic"].default_value = 0.0
for k in ("Specular IOR Level", "Specular"):
    if k in gb.inputs: gb.inputs[k].default_value = 1.0; break
red = mat("RossoDett", (0.62, 0.01, 0.005, 1), 0.2, 0, 1.0)

def setm(o, m):
    o.data.materials.clear(); o.data.materials.append(m)
setm(shell, paint); setm(visor, glass); setm(frame, black)
setm(spoiler, red); setm(spoiler2, black); setm(vent_top, black); setm(chin, black)
# l'alettone usa la vernice: coordinate oggetto -> usa rosso/bianco, ok
# ---------- gruppo che ruota ----------
pivot = bpy.data.objects.new("Pivot", None); sc.collection.objects.link(pivot)
for o in (shell, visor, frame, spoiler, spoiler2, vent_top, chin):
    o.parent = pivot

# ---------- scena ----------
sc.render.resolution_x = W; sc.render.resolution_y = H
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
try:
    sc.render.engine = "BLENDER_EEVEE"
except Exception:
    sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.view_settings.view_transform = "Standard"
try:
    sc.eevee.use_raytracing = True
except Exception: pass
# mondo: scuro con leggero cielo per i riflessi
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.02, 0.02, 0.025, 1); bg.inputs[1].default_value = 0.6
def area(name, loc, energy, size, color=(1, 1, 1)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    l = bpy.context.active_object; l.name = name; l.data.energy = energy; l.data.size = size; l.data.color = color
    d = (Vector((0, 0, 0)) - Vector(loc)); l.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return l
area("Key", (3.2, -3.0, 3.6), 900, 3.2)
area("Fill", (-3.4, -2.4, 1.2), 260, 3.0, (0.8, 0.85, 1.0))
area("RimRosso", (-2.8, 3.2, 2.2), 1100, 2.2, (1.0, 0.18, 0.1))
area("RimBianco", (3.0, 3.0, 1.4), 600, 2.0, (1, 1, 1))
area("Top", (0, 0, 4.2), 300, 3.0)
cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 85
cam = bpy.data.objects.new("Cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0.1, -7.4, 1.9)
cam.rotation_euler = (Vector((0.1, 0, -0.02)) - cam.location).to_track_quat("-Z", "Y").to_euler()

# riflesso: piano nero lucido molto basso, solo per ombra morbida (trasparente fuori)
if PREV:
    sc.frame_set(1)
    sc.render.filepath = os.path.join(OUT, "anteprima.png")
    pivot.rotation_euler = (0, 0, math.radians(-35))
    bpy.ops.render.render(write_still=True)
else:
    for i in range(NF):
        pivot.rotation_euler = (0, 0, math.radians(-i * 360.0 / NF))
        sc.render.filepath = os.path.join(OUT, "f%03d.png" % i)
        bpy.ops.render.render(write_still=True)
print("FINITO")
