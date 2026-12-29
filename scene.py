import bpy, sys, math, random, argparse
from mathutils import Vector, Quaternion, Matrix, Euler
ap=argparse.ArgumentParser()
for k,v in dict(start=0,end=120,step=1,w=960,h=540,spp=24).items(): ap.add_argument("--"+k,type=int,default=v)
ap.add_argument("--out",default="frames"); ap.add_argument("--assets",default=".")
a=ap.parse_args(); random.seed(3)
bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene
V=Vector

def mat(name,col,rough=.6,emit=0):
    m=bpy.data.materials.new(name); m.use_nodes=True
    b=m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value=(*col,1); b.inputs["Roughness"].default_value=rough
    if emit:
        b.inputs["Emission Color"].default_value=(*col,1); b.inputs["Emission Strength"].default_value=emit
    return m
def obj(o,m=None):
    if m: o.data.materials.append(m)
    return o
def box(p,s,m):
    bpy.ops.mesh.primitive_cube_add(size=1,location=p); o=bpy.context.object; o.scale=s; return obj(o,m)

# ---- characters ----
def imp(name):
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"{a.assets}/{name}.glb")
    new=[o for o in bpy.data.objects if o not in before]
    arm=[o for o in new if o.type=="ARMATURE"][0]
    meshes=[]
    for o in new:
        if o.type=="MESH":
            if o.name.startswith("Icosphere"): bpy.data.objects.remove(o)
            else: meshes.append(o)
    return arm,meshes
def short(n): return n.split(":")[-1]

class Char:
    def __init__(s,name):
        s.arm,s.meshes=imp(name)
        if s.arm.animation_data: s.arm.animation_data_clear()
        for p in s.arm.pose.bones: p.matrix_basis.identity()
        bpy.context.view_layer.update()
        s.mw=s.arm.matrix_world.to_quaternion()
        s.bones={short(b.name):b for b in s.arm.data.bones}
        s.rest={k:s.mw@b.matrix_local.to_quaternion() for k,b in s.bones.items()}
        s.head={k:s.arm.matrix_world@b.head_local for k,b in s.bones.items()}
        s.root=bpy.data.objects.new(name+"_root",None); S.collection.objects.link(s.root)
        s.arm.parent=s.root
        s.hip=s.head["Hips"].z
    def pose(s,world):
        """world: bone -> world rotation (character facing -Y)"""
        A={}
        for b in s.arm.data.bones:   # parents come first
            k=short(b.name); rest=b.matrix_local.to_quaternion()
            par=A[b.parent.name] if b.parent else Quaternion()
            rel=(b.parent.matrix_local.to_quaternion().inverted()@rest) if b.parent else rest
            base=par@rel
            q=Quaternion()
            if k in world:
                q=base.inverted()@(s.mw.inverted()@world[k])
            s.arm.pose.bones[b.name].rotation_mode="QUATERNION"
            s.arm.pose.bones[b.name].rotation_quaternion=q
            A[b.name]=base@q
    CHILD={"Spine":"Spine1","Spine1":"Spine2","Neck":"Head"}
    for side in ("Left","Right"):
        CHILD.update({side+"UpLeg":side+"Leg",side+"Leg":side+"Foot",side+"Foot":side+"ToeBase",
                      side+"Arm":side+"ForeArm",side+"ForeArm":side+"Hand"})
    def aim(s,k,d):
        c=s.CHILD[k]; r=(s.head[c]-s.head[k]).normalized()
        return r.rotation_difference(V(d).normalized())@s.rest[k]
    def dirs(s,spec):
        return {k:s.aim(k,d) for k,d in spec.items()}

def stance(crouch=0,arms=.25):
    d={}
    for n,x in (("Left",1),("Right",-1)):
        d[n+"UpLeg"]=(.18*x+.1*x*crouch,-.45*crouch,-1)
        d[n+"Leg"]=(.05*x,.5*crouch,-1)
        d[n+"Foot"]=(.1*x,-1,-.55)
        d[n+"Arm"]=(x*(arms),0,-1)
        d[n+"ForeArm"]=(x*arms,-.35-crouch*.6,-1+crouch*.8)
    d["Spine"]=(0,-.3*crouch,1); d["Spine1"]=(0,-.25*crouch,1); d["Neck"]=(0,-.1,1)
    return d
def cheer(t):
    d=stance(0)
    for n,x in (("Left",1),("Right",-1)):
        d[n+"Arm"]=(x*.55,0,.8+.1*math.sin(t*9)); d[n+"ForeArm"]=(x*.2,-.1,1)
    return d
def mix(d0,d1,t):
    t=max(0,min(1,t)); t=t*t*(3-2*t)
    return {k:V(d0[k]).normalized().lerp(V(d1[k]).normalized(),t) for k in d0}
def key(frames,f):
    if f<=frames[0][0]: return frames[0][1]
    for (f0,d0),(f1,d1) in zip(frames,frames[1:]):
        if f<=f1: return mix(d0,d1,(f-f0)/(f1-f0))
    return frames[-1][1]

# run cycle: real motion clip from Xbot, transferred by world-space rotation deltas
def run_clip():
    arm,meshes=imp("Xbot")
    act=[x for x in bpy.data.actions if x.name.startswith("run")][0]
    for t in list(arm.animation_data.nla_tracks): arm.animation_data.nla_tracks.remove(t)
    arm.animation_data.action=act
    mw=arm.matrix_world.to_quaternion()
    rest={short(b.name):mw@b.matrix_local.to_quaternion() for b in arm.data.bones}
    f0,f1=act.frame_range; clip=[]
    for i in range(24):
        fr=f0+(f1-f0)*i/24
        S.frame_set(int(fr),subframe=fr-int(fr))
        clip.append({short(p.name):(mw@p.matrix.to_quaternion())@rest[short(p.name)].inverted() for p in arm.pose.bones})
    for o in meshes+[arm]: bpy.data.objects.remove(o)
    return clip
CLIP=run_clip()

kicker=Char("Michelle"); keeper=Char("Michelle")
skin=mat("skin",(.33,.14,.075),.55)
def dress(c,shirt,short_,sock,glove=None):
    boot=mat("boot",(.012,.012,.012),.3)
    for o in c.meshes:
        o.data=o.data.copy(); ms=o.data.materials
        base=len(ms)
        for m in (shirt,short_,sock,boot,skin,glove or skin): ms.append(m)
        names=[short(g.name) for g in o.vertex_groups]
        mw=o.matrix_world
        for p in o.data.polygons:
            w={}
            for i in p.vertices:
                for g in o.data.vertices[i].groups: w[names[g.group]]=w.get(names[g.group],0)+g.weight
            if not w: continue
            k=max(w,key=w.get); pt=mw@p.center
            def along(x,y): d=c.head[y]-c.head[x]; return (pt-c.head[x]).dot(d)/d.length_squared
            side="Left" if k.startswith("Left") else "Right"
            r=None
            if k.startswith("Spine") or k.endswith("Shoulder"): r=0
            elif k=="Hips": r=1
            elif k.endswith("Leg"): r=1 if pt.z>c.head[side+"Leg"].z+.1 else 2
            elif k.endswith("ForeArm"): r=4
            elif k.endswith("Arm"): r=0 if along(k,side+"ForeArm")<.55 else 4
            elif "Foot" in k or "Toe" in k: r=3
            elif "Hand" in k: r=5
            if r is not None: p.material_index=base+r
red=mat("red",(.5,.006,.01),.65); wht=mat("wht",(.75,.75,.75),.65)
dress(kicker,red,wht,red)
dress(keeper,mat("yel",(.75,.55,.005),.6),mat("blk",(.012,.012,.015),.6),mat("yel2",(.75,.55,.005),.7),mat("glv",(.1,.8,.2),.5))
def runpose(c,phase):
    d=CLIP[int(phase*24)%24]
    return {k:d[k]@c.rest[k] for k in c.rest if k in d}
def blendq(q0,q1,t):
    return {k:q0.get(k,q1[k]).slerp(q1[k],t) if k in q1 else q0[k] for k in set(q0)|set(q1)}

wind=stance(0,.6); wind.update({"RightUpLeg":(-.15,.75,-.65),"RightLeg":(0,.95,.2),"LeftUpLeg":(.1,-.3,-1),"LeftLeg":(0,.25,-1),
  "LeftArm":(.9,-.2,.1),"LeftForeArm":(.7,-.6,.2),"RightArm":(-.6,.5,-.5),"Spine":(0,-.2,1)})
hit=dict(wind); hit.update({"RightUpLeg":(-.05,-.55,-.85),"RightLeg":(0,-.25,-1),"RightFoot":(0,-.8,-.6),"Spine":(0,-.05,1)})
follow=dict(hit); follow.update({"RightUpLeg":(.25,-1,-.05),"RightLeg":(.15,-1,.15),"Spine":(0,.25,1),"RightArm":(-.9,.1,.2)})

def place(c,x,y,z=0,yaw=0,roll=0):
    R=Matrix.Rotation(yaw,4,"Z")@Matrix.Rotation(roll,4,"Y")
    piv=V((0,0,c.hip))
    c.root.matrix_world=Matrix.Translation(V((x,y,z))+piv)@R@Matrix.Translation(-piv)

# ---- pitch, goal, net, ball ----
g=mat("grass",(.03,.16,.025),.85); nt=g.node_tree; b=nt.nodes["Principled BSDF"]
tc=nt.nodes.new("ShaderNodeNewGeometry")
n1=nt.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value=38; n1.inputs["Detail"].default_value=6
wv=nt.nodes.new("ShaderNodeTexWave"); wv.bands_direction="Y"; wv.wave_profile="SIN"; wv.inputs["Scale"].default_value=.09
for t in (n1,wv): nt.links.new(tc.outputs["Position"],t.inputs["Vector"])
rmp=nt.nodes.new("ShaderNodeValToRGB"); e=rmp.color_ramp.elements
e[0].position=.3; e[0].color=(.012,.075,.012,1); e[1].position=.75; e[1].color=(.05,.2,.03,1)
add=nt.nodes.new("ShaderNodeMath"); add.operation="MULTIPLY_ADD"; add.inputs[1].default_value=.18
nt.links.new(wv.outputs["Fac"],add.inputs[0]); nt.links.new(n1.outputs["Fac"],add.inputs[2])
nt.links.new(add.outputs[0],rmp.inputs["Fac"]); nt.links.new(rmp.outputs[0],b.inputs["Base Color"])
bm=nt.nodes.new("ShaderNodeBump"); bm.inputs["Strength"].default_value=.7; bm.inputs["Distance"].default_value=.03
nt.links.new(n1.outputs["Fac"],bm.inputs["Height"]); nt.links.new(bm.outputs[0],b.inputs["Normal"])
bpy.ops.mesh.primitive_plane_add(size=120); obj(bpy.context.object,g)
white=mat("white",(.8,.8,.8),.4)
for p,s in (((0,0,.004),(40,.12,.002)),((0,-16.5,.004),(40.3,.12,.002)),((-20.15,-8.25,.004),(.12,16.5,.002)),((20.15,-8.25,.004),(.12,16.5,.002)),
            ((0,-5.5,.004),(18.3,.12,.002)),((-9.15,-2.75,.004),(.12,5.5,.002)),((9.15,-2.75,.004),(.12,5.5,.002))): box(p,s,white)
bpy.ops.mesh.primitive_cylinder_add(radius=.11,depth=.004,location=(0,-11,.004)); obj(bpy.context.object,white)
def tube(p0,p1,r,m):
    d=V(p1)-V(p0); bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=d.length,location=V(p0)+d/2,vertices=20)
    o=bpy.context.object; o.rotation_mode="QUATERNION"; o.rotation_quaternion=V((0,0,1)).rotation_difference(d.normalized()); return obj(o,m)
for x in (-3.66,3.66):
    tube((x,0,0),(x,0,2.44),.06,white); tube((x,0,2.44),(x,1.4,2.2),.025,white); tube((x,2,0),(x,1.4,2.2),.025,white)
tube((-3.66,0,2.44),(3.66,0,2.44),.06,white)
net=mat("net",(.55,.55,.55),.8)
def netline(pts):
    c=bpy.data.curves.new("n","CURVE"); c.dimensions="3D"; c.bevel_depth=.006; c.bevel_resolution=0
    s=c.splines.new("POLY"); s.points.add(len(pts)-1)
    for i,p in enumerate(pts): s.points[i].co=(*p,1)
    o=bpy.data.objects.new("n",c); S.collection.objects.link(o); obj(o,net)
prof=[(0,2.44),(1.4,2.2),(2,0)]
for i in range(50): 
    x=-3.66+7.32*i/49; netline([(x,y,z) for y,z in prof])
for (y0,z0),(y1,z1),n in ((prof[0],prof[1],10),(prof[1],prof[2],16)):
    for i in range(n+1):
        t=i/n; netline([(-3.66,y0+(y1-y0)*t,z0+(z1-z0)*t),(3.66,y0+(y1-y0)*t,z0+(z1-z0)*t)])
for x in (-3.66,3.66):
    for i in range(1,15):
        z=i*.16; netline([(x,0,z),(x,2-.6*z/2.2,z)])
    for i in range(1,12):
        y=i*.17; netline([(x,y,0),(x,y,2.44-.17*y if y<1.4 else 2.2*(2-y)/.6)])

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4,radius=.11); ball=bpy.context.object
ball.data.materials.append(mat("bw",(.85,.85,.85),.35)); ball.data.materials.append(mat("bk",(.01,.01,.01),.35))
P=(1+5**.5)/2
spots=[V(v).normalized() for i in (-1,1) for j in (-P,P) for v in ((0,i,j),(i,j,0),(j,0,i))]
for f in ball.data.polygons:
    f.material_index=int(max(f.center.normalized().dot(s) for s in spots)>.93); f.use_smooth=True

# ---- crowd: instanced posed humans ----
crowdsrc=Char("Michelle")
variants=[]
for i,spec in enumerate((stance(0,.2),cheer(0),mix(stance(0),cheer(1),.55))):
    crowdsrc.pose(crowdsrc.dirs(spec)); bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get()
    parts=[]
    for m in crowdsrc.meshes:
        me=bpy.data.meshes.new_from_object(m.evaluated_get(dg)); me.transform(m.matrix_world); parts.append(me)
    variants.append(parts)
for m in crowdsrc.meshes+[crowdsrc.arm,crowdsrc.root]: bpy.data.objects.remove(m)
tints=[]
for col in ((.5,.02,.02),(.02,.06,.4),(.6,.6,.6),(.7,.45,.02),(.03,.03,.04),(.03,.25,.1)): tints.append(mat("shirt",col,.8))
concrete=mat("conc",(.04,.04,.045),.9)
people=[]
for row in range(11):
    y=7+row*.9; z=.5+row*.52
    box((0,y+.3,z/2),(46,.9,z),concrete)
    for i in range(62):
        x=-21+i*.69+random.uniform(-.1,.1); v=random.randrange(3)
        root=bpy.data.objects.new("p",None); S.collection.objects.link(root); root.location=(x,y,z-.35); root.scale=[random.uniform(.9,1.05)]*3
        objs=[]
        tint=random.choice(tints)
        for me in variants[v]:
            o=bpy.data.objects.new("pm",me); S.collection.objects.link(o); o.parent=root; objs.append(o)
            if random.random()<.75:
                o.material_slots[0].link="OBJECT"; o.material_slots[0].material=tint
        people.append((root,objs,z-.35,random.random(),v))
box((0,6.2,.55),(46,.15,1.1),mat("ad",(.01,.04,.25),.3,1.5))
box((0,18,9),(60,.3,8),concrete)

# ---- lights, sky, camera ----
w=bpy.data.worlds.new("w"); S.world=w; w.use_nodes=True
bg=w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value=(.004,.008,.025,1)
lamp=mat("lamp",(1,.96,.9),.5,40)
for x,y in ((-18,-20),(18,-20),(-20,12),(20,12)):
    l=bpy.data.lights.new("f","AREA"); l.energy=4600; l.size=2.2; l.color=(1,.96,.92)
    o=bpy.data.objects.new("f",l); S.collection.objects.link(o); o.location=(x,y,15)
    o.rotation_euler=(V((0,-4,0))-o.location).to_track_quat("-Z","Y").to_euler()
    if y>0:
        tube((x,y+7,0),(x,y+7,14),.2,concrete)
        for i in range(4):
            for j in range(3): box((x-.9+i*.6,y+7,14+j*.45),(.4,.1,.3),lamp)
cam=bpy.data.cameras.new("c"); cam.lens=34; co=bpy.data.objects.new("c",cam); S.collection.objects.link(co); S.camera=co
cam.dof.use_dof=True; cam.dof.aperture_fstop=.55

SPOT=V((0,-11,.11)); CORNER=V((3.15,.9,2.02))
def update(f):
    t=f/24
    # kicker
    start=V((-1.9,-15,0)); plant=V((-.2,-11.55,0))
    u=min(1,f/36); p=start.lerp(plant,u)
    face=plant-start; yaw=math.atan2(face.x,-face.y)
    run=runpose(kicker,f/17)
    kick=kicker.dirs(key([(36,wind),(42,hit),(50,follow),(62,stance(0,.35)),(72,cheer(t))],f) if f<72 else cheer(t))
    w_=max(0,min(1,(f-32)/6))
    q=run if w_==0 else blendq(run,kick,w_)
    kicker.pose(q)
    jump=max(0,math.sin((f-72)*.33))*.25 if f>=72 else 0
    bob=abs(math.sin(f/17*2*math.pi))*.05*(1-w_)
    yaw2=yaw*(1-w_)+math.pi*w_
    place(kicker,p.x,p.y,bob+jump,yaw2)
    # ball
    if f<=42: b=SPOT.copy()
    elif f<=60:
        u=(f-42)/18; b=SPOT.lerp(CORNER,u); b.z+=math.sin(u*math.pi)*.35
    else:
        u=min(1,(f-60)/16); b=CORNER.lerp(V((2.9,1.5,.11)),u); b.z=max(.11,CORNER.z*(1-u*u))
    ball.location=b; ball.rotation_euler=(-max(0,min(f,70)-42)*.6,0,max(0,f-42)*.15)
    # keeper dives toward -x, the wrong side
    ready=stance(.8,.7); dive=stance(.1)
    for n,x in (("Left",1),("Right",-1)):
        dive[n+"Arm"]=(x*.25,0,1); dive[n+"ForeArm"]=(x*.05,-.1,1)
    dive["RightUpLeg"]=(-.45,0,-1)
    keeper.pose(keeper.dirs(key([(40,ready),(50,dive)],f)))
    u=max(0,min(1,(f-44)/18)); e=u*u*(3-2*u)
    bounce=math.sin(f*.45)*.03 if f<40 else 0
    # hips travel on an arc and finish just above the grass
    hz=keeper.hip*(1-e)+.28*e+math.sin(e*math.pi)*.55
    place(keeper,-2.5*e,-.35,hz-keeper.hip+bounce,0,-math.radians(86)*e)
    # crowd
    for root,objs,z,ph,v in people:
        amp=.04 if f<60 else (.35 if v else .15)
        root.location.z=z+max(0,math.sin(t*9+ph*6.28))*amp*min(1,.3 if f<60 else (f-60)/6)
        if f>=60 and v==0 and ph<.8:
            for o,me in zip(objs,variants[1]): o.data=me
        elif v==0:
            for o,me in zip(objs,variants[0]): o.data=me
    # camera
    s=max(0,min(1,(f-30)/55)); s=s*s*(3-2*s)
    eye=V((-4.6,-18.4,1.55)).lerp(V((-2.6,-14.6,1.9)),s)
    aim=V((-.4,-9.5,1.0)).lerp(V((1.0,-1.5,1.35)),s)
    co.location=eye; co.rotation_euler=(aim-eye).to_track_quat("-Z","Y").to_euler()
    cam.dof.focus_distance=(V((b.x,b.y,1))-eye).length if f>42 else (p+V((0,0,1))-eye).length

S.render.engine="CYCLES"; S.cycles.samples=a.spp; S.cycles.use_denoising=True; S.cycles.denoiser="OPENIMAGEDENOISE"
S.cycles.max_bounces=4; S.cycles.use_adaptive_sampling=True
S.render.resolution_x=a.w; S.render.resolution_y=a.h; S.render.use_persistent_data=True
S.view_settings.view_transform="AgX"; S.view_settings.look="AgX - Medium High Contrast"; S.view_settings.exposure=-.25
import time
for f in range(a.start,a.end,a.step):
    t=time.time(); update(f); S.render.filepath=f"{a.out}/f{f:04d}.png"
    bpy.ops.render.render(write_still=True); print("FRAME",f,round(time.time()-t,1),flush=True)
