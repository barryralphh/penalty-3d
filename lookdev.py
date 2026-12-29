# Render ONE frame of scene.py in one look. Usage: python lookdev.py <variant 0-19>
import sys, os, math
N = int(sys.argv[1]); FRAME = 54
src = open("scene.py").read().split("import time\nfor f in range")[0]
sys.argv = ["scene.py"]
exec(src)

def sun(energy, color, frm, angle=0.5):
    l = bpy.data.lights.new("sun", "SUN"); l.energy = energy; l.color = color; l.angle = math.radians(angle)
    o = bpy.data.objects.new("sun", l); S.collection.objects.link(o)
    o.rotation_euler = (-V(frm)).to_track_quat("-Z", "Y").to_euler()
def floods(scale=1, size=None, color=None):
    for o in S.collection.objects:
        if o.type == "LIGHT" and o.data.type == "AREA":
            o.data.energy *= scale
            if size: o.data.size = size
            if color: o.data.color = color(o.location.x)
def sky(col, strength=1):
    bg.inputs["Color"].default_value = (*col, 1); bg.inputs["Strength"].default_value = strength
def moon_disc():
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.3, location=(9, 30, 17))
    obj(bpy.context.object, mat("moon", (.7, .78, 1), .5, 6))
def camera(eye, aim, lens):
    co.location = V(eye); co.rotation_euler = (V(aim) - V(eye)).to_track_quat("-Z", "Y").to_euler()
    cam.lens = lens; cam.dof.focus_distance = (V((1.5, -1, 1)) - V(eye)).length
def grass():
    return g.node_tree.nodes["Principled BSDF"]

def base(): pass
def golden(): floods(.12); sun(4, (1, .6, .28), (-1, -.5, .28)); sky((.35, .22, .16), .6)
def noon(): floods(0); sun(4.5, (1, .96, .9), (-.4, -.6, 1)); sky((.25, .45, .85), .8)
def overcast(): floods(.1); sky((.55, .6, .68), 1.3)
def sunset(): floods(.3); sun(3, (1, .35, .12), (1, .2, .16)); sky((.3, .08, .12), .8)
def moonlit(): floods(.1); sun(1.2, (.35, .5, 1), (.6, .5, .7), 1); sky((.008, .018, .06)); moon_disc()
def sun_moon(): floods(.1); sun(3.2, (1, .55, .25), (-1, -.4, .3)); sun(1.6, (.3, .48, 1), (1, .3, .55)); sky((.05, .04, .12)); moon_disc()
def hard_floods(): floods(1.4, .25)
def warm_cool(): floods(1, None, lambda x: (1, .62, .35) if x < 0 else (.4, .6, 1))
def rim(): floods(.6); sun(3.5, (.75, .85, 1), (.3, 1, .45))
def haze():
    m = bpy.data.materials.new("haze"); m.use_nodes = True; nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"]); v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Density"].default_value = .012; v.inputs["Anisotropy"].default_value = .5
    nt.links.new(v.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    box((0, 0, 10), (60, 50, 20), m)
def wet(): grass().inputs["Roughness"].default_value = .22
def rough_grass(): bm.inputs["Strength"].default_value = 1; bm.inputs["Distance"].default_value = .12
def calm_crowd():
    for m in tints:
        c = m.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
        c.default_value = (*[x * .28 for x in c.default_value[:3]], 1)
def blur_back(): cam.dof.aperture_fstop = .2
def long_lens(): camera((-6, -24, 2.2), (.8, -3, 1.2), 65)
def low_cam(): camera((-3.2, -15, .35), (.6, -2, 1.4), 30)
def punchy(): S.view_settings.look = "AgX - High Contrast"; S.view_settings.exposure = .15
def samples(): S.cycles.samples = 128
def hd(): S.render.resolution_x = 1920; S.render.resolution_y = 1080; S.cycles.samples = 96

LOOKS = [base, golden, noon, overcast, sunset, moonlit, sun_moon, hard_floods, warm_cool, rim,
         haze, wet, rough_grass, calm_crowd, blur_back, long_lens, low_cam, punchy, samples, hd]
import time
t = time.time(); update(FRAME); LOOKS[N]()
os.makedirs("out", exist_ok=True)
S.render.filepath = f"out/{N:02d}_{LOOKS[N].__name__}.png"
bpy.ops.render.render(write_still=True)
print("LOOK", N, LOOKS[N].__name__, round(time.time() - t, 1), flush=True)
open(f"out/{N:02d}_{LOOKS[N].__name__}.txt", "w").write(str(round(time.time() - t, 1)))
