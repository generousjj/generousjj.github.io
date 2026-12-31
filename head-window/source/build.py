# Corridor in metres. x right, y into the scene, z up. The glass is y = 0.
import bpy,math,random,glob,os,sys
from mathutils import Vector,Euler,Matrix,noise
R=random.Random(4)
ROOT=os.path.dirname(os.path.abspath(__file__))
W2,HT,LEN=2.0,2.8,16.0
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene

# ---------- materials ----------
def tex(n,k):
    im=bpy.data.images.load(glob.glob(f'{ROOT}/ph/a/{n}/2k/*_{k}_2k.*')[0],check_existing=True)
    im.colorspace_settings.name='sRGB' if k=='diff' else 'Non-Color'; return im
class N:
    def __init__(s,name):
        s.m=bpy.data.materials.new(name); s.m.use_nodes=True; s.t=s.m.node_tree; s.n=s.t.nodes; s.l=s.t.links
        s.n.clear(); s.out=s.n.new('ShaderNodeOutputMaterial'); s.b=s.n.new('ShaderNodeBsdfPrincipled')
        s.b.inputs['Roughness'].default_value=1; s.b.inputs['Specular IOR Level'].default_value=0
        s.l.new(s.b.outputs[0],s.out.inputs[0])
        s.uv=s.n.new('ShaderNodeUVMap'); s.uv.uv_map='src'; s.g=s.n.new('ShaderNodeNewGeometry').outputs['Position']
        x=s.n.new('ShaderNodeSeparateXYZ'); s.l.new(s.g,x.inputs[0]); s.x,s.y,s.z=x.outputs
    def put(s,sock,v):
        if hasattr(v,'node'): s.l.new(v,sock)
        else: sock.default_value=(*v,1) if isinstance(v,tuple) and len(v)==3 and sock.type=='RGBA' else v
    def map(s,scale,off=(0,0,0)):
        m=s.n.new('ShaderNodeMapping'); s.l.new(s.uv.outputs[0],m.inputs[0]); m.inputs['Scale'].default_value=(1/scale,)*3; m.inputs['Location'].default_value=off; return m.outputs[0]
    def img(s,n,k,v):
        t=s.n.new('ShaderNodeTexImage'); t.image=tex(n,k); s.l.new(v,t.inputs[0]); return t.outputs[0]
    def noise(s,scale,detail=6,rough=.6,stretch=(1,1,1),off=0):
        m=s.n.new('ShaderNodeMapping'); s.l.new(s.g,m.inputs[0]); m.inputs['Scale'].default_value=stretch; m.inputs['Location'].default_value=(off,off*1.7,off*.3)
        t=s.n.new('ShaderNodeTexNoise'); s.l.new(m.outputs[0],t.inputs['Vector']); t.inputs['Scale'].default_value=scale; t.inputs['Detail'].default_value=detail; t.inputs['Roughness'].default_value=rough
        return t.outputs[0]
    def math(s,op,a,b=0.0,c=None):
        m=s.n.new('ShaderNodeMath'); m.operation=op; s.put(m.inputs[0],a); s.put(m.inputs[1],b)
        if c is not None: s.put(m.inputs[2],c)
        return m.outputs[0]
    def step(s,v,a,b):
        m=s.n.new('ShaderNodeMapRange'); m.interpolation_type='SMOOTHSTEP'; s.put(m.inputs[0],v)
        if a<b: vals=(a,b,0,1)
        else: vals=(b,a,1,0)
        for i,q in enumerate(vals): m.inputs[i+1].default_value=q
        return m.outputs[0]
    def mix(s,f,a,b,mode='MIX'):
        m=s.n.new('ShaderNodeMix'); m.data_type='RGBA'; m.blend_type=mode; s.put(m.inputs[0],f); s.put(m.inputs[6],a); s.put(m.inputs[7],b); return m.outputs[2]
    def hsv(s,c,h=.5,sat=1,v=1):
        m=s.n.new('ShaderNodeHueSaturation'); m.inputs[0].default_value=h; m.inputs[1].default_value=sat; m.inputs[2].default_value=v; s.put(m.inputs['Color'],c); return m.outputs[0]
    def finish(s,col,heights):
        s.put(s.b.inputs['Base Color'],col); prev=None
        for h,d in heights:
            b=s.n.new('ShaderNodeBump'); b.inputs['Distance'].default_value=d; b.inputs['Strength'].default_value=1; s.l.new(h,b.inputs['Height'])
            if prev: s.l.new(prev,b.inputs['Normal'])
            prev=b.outputs[0]
        if prev: s.l.new(prev,s.b.inputs['Normal'])
        return s.m

def wallmat(name,ceiling=False,off=0.0):
    n=N(name); add=lambda a,b:n.math('ADD',a,b); mul=lambda a,b:n.math('MULTIPLY',a,b)
    v1=n.map(2.3,(off,off*.6,0)); v2=n.map(1.9,(.3+off,.1,0)); v3=n.map(2.6,(.55+off,.35,0))
    base=n.mix(n.step(n.noise(.9,off=3+off),.45,.6),n.hsv(n.img('dirty_concrete','diff',v1),sat=.7,v=1.0),n.hsv(n.img('worn_mossy_plasterwall','diff',v2),sat=.6,v=1.1))
    old=n.hsv(n.img('cracked_concrete_wall','diff',v2),sat=.45,v=1.12)
    hOld=n.img('cracked_concrete_wall','disp',v2)
    c=n.mix(n.step(n.noise(1.3,8,off=9+off),.44,.5),base,old)
    # brick showing through
    br=n.step(n.noise(.7,9,.62,off=21+off),.62,.635)
    if not ceiling: c=n.mix(br,c,n.hsv(n.img('damaged_plaster','diff',v3),sat=.8,v=.95))
    # white paint, flaking off in ragged islands
    f=n.noise(1.6,12,.68,off=5+off); fine=n.noise(7,8,.7,off=11+off)
    fl=add(f,mul(fine,.35))
    whiteM=n.step(fl,.715,.70) if not ceiling else n.step(fl,.70,.685)
    whiteM=mul(whiteM,n.math('SUBTRACT',1.0,br)) if not ceiling else whiteM
    white=n.mix(n.noise(2.2,8,off=2),(.72,.72,.66),(.58,.585,.53))
    c=n.mix(whiteM,c,white)
    H=[(hOld,.012),(whiteM,.004)]
    if not ceiling:
        # sage green dado with a hand-painted, broken top edge
        top=add(n.z,mul(n.math('SUBTRACT',n.noise(2.4,10,.7,off=31+off),.5),.16))
        g0=n.img('painted_concrete','diff',v3)
        green=n.hsv(g0,h=.45,sat=.42,v=1.5)
        gm=mul(n.step(top,1.37,1.355),n.step(add(n.noise(1.9,12,.7,off=40+off),mul(fine,.3)),.73,.715))
        gm=mul(gm,n.math('SUBTRACT',1.0,br))
        c=n.mix(gm,c,green); H+=[(gm,.004),(n.img('painted_concrete','disp',v3),.006)]
        H+=[(mul(br,n.img('damaged_plaster','disp',v3)),.03),(n.math('SUBTRACT',1.0,br),.02)]
    # grime: runs from the top, damp at the floor, soot in corners
    run=mul(n.step(n.noise(3.2,6,.6,(1,1,.07),off=50),.5,.72),n.step(n.z,.6,2.7))
    c=n.mix(mul(run,.55),c,n.mix(1.0,c,(.42,.34,.24),'MULTIPLY'))
    if not ceiling: c=n.mix(mul(n.step(add(n.z,mul(n.noise(2,6,off=7),.6)),.75,.25),.7),c,n.mix(1.0,c,(.3,.27,.2),'MULTIPLY'))
    else: c=n.mix(mul(n.step(n.noise(.8,7,.6,off=60),.5,.68),.75),c,n.mix(1.0,c,(.5,.38,.22),'MULTIPLY'))
    return n.finish(c,H)
def floormat():
    n=N('floor'); mul=lambda a,b:n.math('MULTIPLY',a,b); add=lambda a,b:n.math('ADD',a,b)
    v=n.map(2.4); d=n.map(1.7,(.2,.4,0))
    c=n.hsv(n.img('concrete_floor_damaged_01','diff',v),sat=.75,v=1.75)
    c=n.mix(n.step(n.noise(1.1,9,.65,off=4),.5,.56),c,n.hsv(n.img('dirty_concrete','diff',d),v=.8))
    ax=n.math('ABSOLUTE',n.x)
    dust=n.step(add(mul(ax,.33),n.noise(1.2,10,.7,off=8)),.92,1.04)
    c=n.mix(dust,c,n.hsv(n.img('concrete_debris','diff',d),sat=.7,v=1.0))
    pud=n.step(n.math('SUBTRACT',n.noise(.55,5,.5,off=14.3),mul(ax,.06)),.485,.53); n.pud=pud
    wet=n.step(n.math('SUBTRACT',n.noise(.55,5,.5,off=14.3),mul(ax,.06)),.44,.5)
    c=n.mix(mul(wet,.55),c,n.mix(1.0,c,(.28,.26,.23),'MULTIPLY'))
    dry=n.math('SUBTRACT',1.0,pud)
    m=n.finish(c,[(mul(dry,n.img('concrete_floor_damaged_01','disp',v)),.02),(mul(mul(dust,dry),n.img('concrete_debris','disp',d)),.045)])
    n.maskemit=n.n.new('ShaderNodeEmission'); n.l.new(pud,n.maskemit.inputs[0]); n.maskemit.label='pud'
    return m
def simple(name,texname,scale,sat=1,v=1,d=.004,tint=None):
    n=N(name); u=n.map(scale); c=n.hsv(n.img(texname,'diff',u),sat=sat,v=v)
    if tint: c=n.mix(1.0,c,tint,'MULTIPLY')
    return n.finish(c,[(n.img(texname,'disp',u),d)])
def flat(name,col,var=.25):
    n=N(name); c=n.mix(n.noise(9,8,.7),col,tuple(q*(1-var) for q in col)); return n.finish(c,[(n.noise(14,8,.7),.004)])
MATS=[wallmat('wall'),wallmat('wall2',off=.37),wallmat('ceil',True,.7),floormat(),
  simple('frame','rusty_metal_04',.9,sat=.8,v=1.1),simple('pipeA','green_metal_rust',.6,sat=.5,v=1.5),
  simple('pipeB','rusty_metal_02',.7,sat=.75,v=.85),simple('pipeC','rusty_metal_04',.5),
  simple('chunk','dirty_concrete',.6,sat=.6,v=1.25),flat('flake',(.68,.68,.62)),flat('paper',(.66,.62,.5)),
  simple('brick','damaged_plaster',.5),flat('cable',(.03,.03,.03)),flat('greenflake',(.3,.42,.32)),simple('door','green_metal_rust',1.1,sat=.35,v=2.2)]
MI={m.name:i for i,m in enumerate(MATS)}

# ---------- mesh builder ----------
def warp(p):
    e=noise.noise_vector(p*1.7)*.012+noise.noise_vector(p*7)*.005
    return p+e
class B:
    def __init__(s,name): s.name=name; s.v=[]; s.f=[]; s.m=[]; s.src=[]; s.bk=[]; s.off=0
    def face(s,pts,mat,src,bk):
        i=len(s.v); s.v+=pts; s.f.append(tuple(range(i,i+len(pts)))); s.m.append(MI[mat]); s.src+=src; s.bk+=bk
    def rect(s,o,u,v,mat,step=.12,w=True,uvf=None):
        o,u,v=Vector(o),Vector(u),Vector(v); nu=max(1,round(u.length/step)); nv=max(1,round(v.length/step))
        n=u.cross(v); ax=max(range(3),key=lambda i:abs(n[i])); a,b=[(1,2),(0,2),(0,1)][ax]
        c=o+u/2+v/2; k=1/(max(c.y,0)+5); s.off+=1
        P=[[o+u*i/nu+v*j/nv for j in range(nv+1)] for i in range(nu+1)]
        Q=[[warp(p) for p in r] for r in P] if w else P
        base=len(s.v); s.v+=[q for r in Q for q in r]; idx=lambda i,j:base+i*(nv+1)+j
        for i in range(nu):
            for j in range(nv):
                cs=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
                s.f.append(tuple(idx(*q) for q in cs)); s.m.append(MI[mat])
                for q in cs:
                    p=P[q[0]][q[1]]; s.src.append((p[a],p[b]))
                    s.bk.append(uvf(p) if uvf else ((u.length*q[0]/nu)*k+s.off*3,(v.length*q[1]/nv)*k))
    def box(s,lo,hi,mat,step=.12,skip='',w=True):
        x0,y0,z0=lo; x1,y1,z1=hi; X,Y,Z=x1-x0,y1-y0,z1-z0
        if 'x' not in skip: s.rect((x0,y1,z0),(0,-Y,0),(0,0,Z),mat,step,w)
        if 'X' not in skip: s.rect((x1,y0,z0),(0,Y,0),(0,0,Z),mat,step,w)
        if 'y' not in skip: s.rect((x0,y0,z0),(X,0,0),(0,0,Z),mat,step,w)
        if 'Y' not in skip: s.rect((x1,y1,z0),(-X,0,0),(0,0,Z),mat,step,w)
        if 'z' not in skip: s.rect((x0,y1,z0),(X,0,0),(0,-Y,0),mat,step,w)
        if 'Z' not in skip: s.rect((x0,y0,z1),(X,0,0),(0,Y,0),mat,step,w)
    def tube(s,path,r,mat,seg=10):
        path=[Vector(p) for p in path]; t0=0
        for a,b in zip(path,path[1:]):
            d=(b-a); L=d.length; d.normalize(); sd=d.cross(Vector((0,0,1)) if abs(d.z)<.9 else Vector((1,0,0))).normalized(); up=sd.cross(d)
            k=1/(max((a.y+b.y)/2,0)+5); s.off+=1; ring=lambda c:[c+(sd*math.cos(q*2*math.pi/seg)+up*math.sin(q*2*math.pi/seg))*r for q in range(seg+1)]
            A,Bb=ring(a),ring(b); base=len(s.v); s.v+=A+Bb
            for q in range(seg):
                s.f.append((base+q,base+seg+1+q,base+seg+2+q,base+q+1)); s.m.append(MI[mat]); C=2*math.pi*r/seg
                uv=[(t0,q*C),(t0+L,q*C),(t0+L,(q+1)*C),(t0,(q+1)*C)]; s.src+=uv; s.bk+=[(x*k-t0*k+s.off*3,y*k) for x,y in uv]
            t0+=L
    def done(s,smooth=False):
        me=bpy.data.meshes.new(s.name); me.from_pydata(s.v,[],s.f)
        for m in MATS: me.materials.append(m)
        me.polygons.foreach_set('material_index',s.m)
        for nm,d in(('src',s.src),('bake',s.bk)):
            l=me.uv_layers.new(name=nm); l.data.foreach_set('uv',[c for q in d for c in q])
        if smooth: me.shade_smooth()
        o=bpy.data.objects.new(s.name,me); sc.collection.objects.link(o); return o
def logy(y,L): return math.log((y+5)/5)/math.log((L+5)/5)
def wall(b,x,holes,mat,flip,L=LEN):
    ys=sorted({0,L,*[q for h in holes for q in h[:2]]}); zs=sorted({0,HT,*[q for h in holes for q in h[2:]]})
    for y0,y1 in zip(ys,ys[1:]):
        for z0,z1 in zip(zs,zs[1:]):
            if any(h[0]<=y0<h[1] and h[2]<=z0<h[3] for h in holes): continue
            uvf=lambda p:(logy(p.y,L),p.z/HT)
            if flip: b.rect((x,y1,z0),(0,y0-y1,0),(0,0,z1-z0),mat,uvf=uvf)
            else: b.rect((x,y0,z0),(0,y1-y0,0),(0,0,z1-z0),mat,uvf=uvf)

WIN=[(2.7,4.7,.95,2.35),(7.0,9.0,.95,2.35),(11.4,13.4,.95,2.35)]
DOOR=[(3.3,4.45,0,2.12),(9.5,10.6,0,2.12)]
TH=.32
wl=B('wallL'); wall(wl,-W2,DOOR,'wall',False); wl=wl.done()
wr=B('wallR'); wall(wr,W2,WIN,'wall2',True); wr=wr.done()
fl=B('floor'); fl.rect((-W2,0,0),(2*W2,0,0),(0,LEN,0),'floor',.12,uvf=lambda p:(logy(p.y,LEN),(p.x+W2)/(2*W2))); fl=fl.done()
cl=B('ceil'); cl.rect((-W2,LEN,HT),(2*W2,0,0),(0,-LEN,0),'ceil',.12,uvf=lambda p:(logy(p.y,LEN),(p.x+W2)/(2*W2))); cl=cl.done()

t=B('trim'); fr=B('pipes')
for y0,y1,z0,z1 in WIN:                                   # deep window reveals, sill, rusty frames
    t.rect((W2+TH,y0,z0),(-TH,0,0),(0,0,z1-z0),'wall2',.08); t.rect((W2,y1,z0),(TH,0,0),(0,0,z1-z0),'wall2',.08)
    t.rect((W2,y1,z0),(0,y0-y1,0),(TH,0,0),'wall2',.08); t.rect((W2,y0,z1),(0,y1-y0,0),(TH,0,0),'wall2',.08)
    X=W2+TH-.1
    for i in range(5):
        y=y0+(y1-y0)*i/4; fr.box((X,y-.02,z0),(X+.04,y+.02,z1),'frame',.5,'zZ',False)
    for i in range(4):
        z=z0+(z1-z0)*i/3
        for j in range(4):
            if i in(1,2) and R.random()<.18: continue
            ya=y0+(y1-y0)*j/4; fr.box((X,ya,z-.018),(X+.035,ya+(y1-y0)/4,z+.018),'frame',.5,'yY',False)
for y0,y1,z0,z1 in DOOR:
    t.rect((-W2,y0,0),(-TH,0,0),(0,0,z1),'wall',.08); t.rect((-W2-TH,y1,0),(TH,0,0),(0,0,z1),'wall',.08)
    t.rect((-W2-TH,y0,z1),(0,y1-y0,0),(TH,0,0),'wall',.08); t.rect((-W2-TH,y0,0),(TH,0,0),(0,y1-y0,0),'floor',.12)
    for y in(y0,y1): t.box((-W2-.02,y-.045,0),(-W2+.025,y+.045,z1+.05),'door',.3,'',False)
    t.box((-W2-.02,y0-.045,z1-.02),(-W2+.03,y1+.045,z1+.07),'door',.3,'',False)
for y in(1.9,6.0,10.2+.9,14.6):                                # beams and pilasters
    t.box((-W2,y-.17,HT-.3),(W2,y+.17,HT+.05),'ceil',.12,'xXZ')
    if not any(a-.2<y<b+.2 for a,b,_,_ in DOOR): t.box((-W2-.05,y-.17,0),(-W2+.16,y+.17,HT-.28),'wall',.1,'xzZ')
    if not any(a-.2<y<b+.2 for a,b,_,_ in WIN): t.box((W2-.16,y-.17,0),(W2+.05,y+.17,HT-.28),'wall2',.1,'XzZ')
[t.box((-W2,i*1.0,0),(-W2+.02,i+1.0,.12),'door',.5,'xzyY') for i in range(16) if not any(a-.5<i+.5<b+.5 for a,b,_,_ in DOOR)]              # skirting, left
DW=.8                                                              # end wall with opening
for a,b in((-W2,-DW),(DW,W2)): t.rect((a,LEN,0),(b-a,0,0),(0,0,HT),'wall')
t.rect((-DW,LEN,2.2),(2*DW,0,0),(0,0,HT-2.2),'wall')
t.rect((-DW,LEN,0),(0,TH,0),(0,0,2.2),'wall'); t.rect((DW,LEN+TH,0),(0,-TH,0),(0,0,2.2),'wall')
t.rect((-DW,LEN+TH,2.2),(2*DW,0,0),(0,-TH,0),'wall'); t.rect((-DW,LEN,0),(2*DW,0,0),(0,TH,0),'floor')
# doors: one hanging half open into the corridor, one leaf ajar at the end
def slab(b,hinge,ang,w,h,mat):
    s0=len(b.v); b.box((0,0,.02),(w,.045,h),mat,.4,'',False)
    b.box((.12,-.012,1.15),(w-.12,0,h-.2),mat,.4,'Y',False); b.box((.12,-.012,.2),(w-.12,0,.95),mat,.4,'Y',False)
    M=Matrix.Translation(hinge)@Matrix.Rotation(ang,4,'Z')
    b.v[s0:]=[M@v for v in b.v[s0:]]
slab(t,Vector((-W2+.02,10.6,0)),math.radians(-62),1.05,2.08,'door')
slab(t,Vector((-.78,LEN+TH,0)),math.radians(66),.78,2.15,'door')
t=t.done()

r=B('rooms')
def shell(b,x0,x1,y0,y1,front=None,mat='wall',back=None):
    b.rect((x0,y0,0),(x1-x0,0,0),(0,y1-y0,0),'floor',.2); b.rect((x0,y1,HT),(x1-x0,0,0),(0,y0-y1,0),'ceil',.2)
    if back:
        a,c,z0,z1=back
        for p,q,s0,s1 in((x0,a,0,HT),(c,x1,0,HT),(a,c,0,z0),(a,c,z1,HT)): b.rect((p,y1,s0),(q-p,0,0),(0,0,s1-s0),mat,.2)
        b.rect((a,y1,z0),(0,.25,0),(0,0,z1-z0),mat); b.rect((c,y1+.25,z0),(0,-.25,0),(0,0,z1-z0),mat)
        b.rect((a,y1,z0),(c-a,0,0),(0,.25,0),mat); b.rect((a,y1+.25,z1),(c-a,0,0),(0,-.25,0),mat)
        for i in range(4): x=a+(c-a)*i/3; b.box((x-.018,y1+.12,z0),(x+.018,y1+.16,z1),'frame',.6,'zZ',False)
        for i in range(4): z=z0+(z1-z0)*i/3; b.box((a,y1+.12,z-.016),(c,y1+.155,z+.016),'frame',.6,'xX',False)
    else: b.rect((x0,y1,0),(x1-x0,0,0),(0,0,HT),mat,.2)
    if front!='y': b.rect((x1,y0,0),(x0-x1,0,0),(0,0,HT),mat,.2)
XR=-W2-TH
shell(r,-5.6,XR,1.6,7.2,back=(-3.75,-2.7,.95,2.2)); r.rect((-5.6,1.6,0),(0,5.6,0),(0,0,HT),'wall',.2)
r.rect((XR,3.3,0),(0,-1.7,0),(0,0,HT),'wall',.2); r.rect((XR,7.2,0),(0,-2.75,0),(0,0,HT),'wall',.2); r.rect((XR,4.45,2.12),(0,-1.15,0),(0,0,HT-2.12),'wall',.2)
shell(r,-5.2,XR,8.4,13.2); r.rect((-5.2,8.4,0),(0,4.8,0),(0,0,HT),'wall',.2)
r.rect((XR,9.5,0),(0,-1.1,0),(0,0,HT),'wall',.2); r.rect((XR,13.2,0),(0,-2.6,0),(0,0,HT),'wall',.2); r.rect((XR,10.6,2.12),(0,-1.1,0),(0,0,HT-2.12),'wall',.2)
YE=LEN+TH; YB=22.0
shell(r,-2.6,2.6,YE,YB,front='y',back=(-.75,.85,.8,2.3)); r.rect((-2.6,YE,0),(0,YB-YE,0),(0,0,HT),'wall',.2); r.rect((2.6,YB,0),(0,YE-YB,0),(0,0,HT),'wall',.2)
r=r.done()

# ---------- pipes, cables, rubble ----------
p=fr
def run(x,z,rad,mat,y1=LEN,flange=2.0,drop=None):
    n=int(y1/.8); p.tube([(x,y1*i/n,z+.012*math.sin(i*1.3)) for i in range(n+1)],rad,mat,14)
    y=.7
    while y<y1:
        p.tube([(x,y,z),(x,y+.05,z)],rad*1.28,mat,14); p.tube([(x,y+.06,z),(x,y+.11,z)],rad*1.28,mat,14)
        for q in(y,y+.11): # flange faces
            c=Vector((x,q,z)); 
            for a in range(14):
                A,Bq=[c+Vector((math.cos(k*2*math.pi/14),0,math.sin(k*2*math.pi/14)))*rad*1.28 for k in(a,a+1)]
                p.off+=1; p.face([c,A,Bq],mat,[(0,0),(.05,0),(0,.05)],[(p.off*3,0),(p.off*3+.004,0),(p.off*3,.004)])
        p.box((x-.012,y+.5,z+rad),(x+.012,y+.53,HT),'pipeC',.4,'zZ',False)
        y+=flange
run(-1.62,2.28,.095,'pipeC'); run(-1.36,2.36,.06,'pipeB',flange=2.7); run(-1.8,2.02,.045,'pipeA',flange=3.1)
run(1.7,2.38,.11,'pipeB',flange=2.4)
# a broken branch that hangs into view, and a riser
p.tube([(-1.36,2.6,2.36),(-1.1,2.62,2.33),(-.98,2.7,2.1),(-.95,2.74,1.86)],.045,'pipeC',12)
p.tube([(-1.86,6.5,0),(-1.86,6.5,2.02)],.05,'pipeA',12); p.tube([(-1.8,12.6,0),(-1.8,12.6,2.6)],.07,'pipeB',12)
def cable(a,b,sag,n=16,rad=.009):
    a,b=Vector(a),Vector(b); p.tube([a.lerp(b,i/n)-Vector((0,0,sag*4*(i/n)*(1-i/n))) for i in range(n+1)],rad,'cable',5)
cable((-1.1,0.2,2.78),(.2,1.75,2.5),.35); cable((.2,2.1,2.5),(-.9,5.8,2.5),.55); cable((-.3,2.1,2.5),(.9,5.8,2.5),.4)
cable((.9,6.2,2.5),(-.2,10.9,2.5),.5); cable((-1.2,6.2,2.5),(.4,10.9,2.5),.35); cable((1.2,.1,2.7),(1.5,5.8,2.45),.3)
for x,y,l in((-.6,4.2,.9),(.35,7.7,1.1),(.8,3.3,.5)): cable((x,y,HT),(x+.12,y+.08,HT-l),.05,10)
p=p.done(True)

d=B('debris')
def chunk(c,s,mat):
    # squashed, broken lump
    rot=Euler([R.uniform(0,6.3) for _ in range(3)]).to_matrix(); sc3=Vector((s*R.uniform(.7,1.4),s*R.uniform(.6,1.1),s*R.uniform(.35,.8)))
    P=[]
    for x in(-1,1):
        for y in(-1,1):
            for z in(-1,1): v=Vector((x*sc3.x*R.uniform(.55,1),y*sc3.y*R.uniform(.55,1),z*sc3.z*R.uniform(.55,1))); P.append(rot@v)
    lo=min(v.z for v in P); P=[v+Vector((c[0],c[1],c[2]-lo-s*.12)) for v in P]
    k=1/(max(c[1],0)+5)
    for q in((0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)):
        ce=sum(P,Vector())/8; nn=(P[q[1]]-P[q[0]]).cross(P[q[2]]-P[q[0]])
        if nn.dot(sum((P[i] for i in q),Vector())/4-ce)<0: q=q[::-1]
        d.off+=1; L=s*1.6; uv=[(0,0),(L,0),(L,L),(0,L)]; ox,oy=R.random(),R.random()
        d.face([P[i] for i in q],mat,[(a+ox,b+oy) for a,b in uv],[(a*k+d.off*3,b*k) for a,b in uv])
def sheet(c,w,h,mat,curl):
    rot=Matrix.Translation(c)@Matrix.Rotation(R.uniform(0,6.3),4,'Z')@Matrix.Rotation(R.uniform(-.12,.12),4,'X'); k=1/(max(c[1],0)+5); d.off+=1; n=5
    pts=[[rot@Vector((w*(i/n-.5),h*(j-.5),.006+curl*(i/n-.4)**2*w*2)) for j in(0,1)] for i in range(n+1)]
    for i in range(n):
        uv=[(w*i/n,0),(w*(i+1)/n,0),(w*(i+1)/n,h),(w*i/n,h)]
        d.face([pts[i][0],pts[i+1][0],pts[i+1][1],pts[i][1]],mat,uv,[(a*k+d.off*3,b*k) for a,b in uv])
def side(sp=.55): return R.choice((-1,1))*(W2-.06-abs(R.gauss(0,sp)))
def clampx(x): return max(-1.92,min(1.92,x))
for i in range(520):
    y=R.uniform(0.05,1)**1.35*15.5; chunk((clampx(side()),y,0),R.choice((.012,.02,.02,.03,.03,.045)),R.choice(('chunk','chunk','chunk','brick')))
for cx,cy,n,rad in((-1.55,1.15,75,.42),(1.65,5.7,60,.4),(-1.5,7.6,70,.5),(1.5,10.3,50,.5),(-1.6,14,40,.5)):   # heaps
    for i in range(n):
        a=R.uniform(0,6.3); q=rad*abs(R.gauss(0,.55)); chunk((clampx(cx+q*math.cos(a)),cy+q*1.3*math.sin(a),max(0,.17*(1-q/rad))*R.random()),R.choice((.03,.045,.06,.08,.1)),R.choice(('chunk','chunk','brick')))
for i in range(430):
    y=R.uniform(0.02,1)**1.35*15.5; s=R.choice((.012,.02,.03,.04,.06)); sheet((clampx(side(.8)),y,.004),s*1.4,s,R.choice(('flake','flake','greenflake')),R.uniform(.3,1.6))
for i in range(20): sheet((R.uniform(-1.6,1.6),R.uniform(.6,14),.006),.21,.297,'paper',R.uniform(0,.35))
for i in range(60): chunk((R.uniform(-5,-2.4),R.uniform(2,7),0),R.choice((.02,.04,.06)),'chunk')
for i in range(30): chunk((R.uniform(-1.5,1.5),R.uniform(17,21),0),R.choice((.03,.06)),'chunk')
d=d.done()

# ---------- scanned props ----------
props=[]
def prop(name,loc,rot=(0,0,0),s=1,only=None,avoid=None,dec=1.0):
    before=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=glob.glob(f'{ROOT}/ph/a/{name}/1k/*.gltf')[0]); bpy.context.view_layer.update()
    M=Matrix.Translation(loc)@Euler([math.radians(a) for a in rot]).to_matrix().to_4x4()@Matrix.Scale(s,4)
    for o in [o for o in bpy.data.objects if o not in before]:
        if o.type!='MESH' or (only and not o.name.startswith(only)) or (avoid and avoid in o.name): bpy.data.objects.remove(o); continue
        mw=o.matrix_world.copy(); o.parent=None; o.matrix_world=M@mw
        if dec<1: m=o.modifiers.new('d','DECIMATE'); m.ratio=dec
        for ms in o.material_slots:
            for nd in ms.material.node_tree.nodes:
                if nd.type=='BSDF_PRINCIPLED':
                    for k,v in(('Metallic',0),('Specular IOR Level',0)):
                        for l in list(nd.inputs[k].links): ms.material.node_tree.links.remove(l)
                        nd.inputs[k].default_value=v
        for ms in o.material_slots:
            nt=ms.material.node_tree
            for nd in nt.nodes:
                if nd.type!='BSDF_PRINCIPLED': continue
                k=nd.inputs['Base Color']
                if k.is_linked and k.links[0].from_node.type=='MIX':
                    im=[q for q in nt.nodes if q.type=='TEX_IMAGE' and 'diff' in q.image.name][0]; nt.links.new(im.outputs[0],k)
                if 'glass' in ms.material.name:
                    for l in list(k.links): nt.links.remove(l)
                    k.default_value=(.62,.64,.56,1); nd.inputs['Transmission Weight'].default_value=0
        o['near']=1/(max(loc[1],0)+5)*(1.6 if name in('hanging_industrial_lamp',) else 1); props.append(o)
prop('hanging_industrial_lamp',(.95,-.35,2.86),(0,0,25),.85)
prop('hanging_industrial_lamp',(.1,7.9,2.8),(4,3,80),1,dec=.5)
prop('caged_hanging_light',(-.25,4.6,2.8),(0,7,86),1,dec=.35)
prop('metal_trash_can',(1.9,1.35,0),(0,0,200),.8,only='metal_trash_can_rust',dec=.6)
prop('SchoolChair_01',(-.85,2.75,.27),(-96,0,35),1,dec=.6)
prop('Television_01',(-1.45,5.3,0),(0,0,58),1.05)
prop('old_bed_frame',(-3.35,5.75,0),(0,0,8),1,dec=.3)
prop('tool_cart',(1.35,6.35,0),(0,0,96),1,dec=.3)
prop('cardboard_box_01',(1.55,2.35,0),(0,0,30),1.05,dec=.2)
prop('trashbag',(1.5,9.7,0),(0,0,70),1.1,dec=.6)
prop('painted_wooden_chair_01',(.15,19.2,0),(0,0,200),1)
prop('power_box_01',(-1.93,2.55,1.55),(0,0,90),1.15,dec=.3)
prop('korean_fire_extinguisher_01',(-1.78,8.6,0),(0,0,75),1,dec=.4)
prop('wooden_bucket_01',(-.35,11.6,0),(0,0,75),1,dec=.6)
prop('can_rusted',(.42,1.25,.055),(90,0,65),1,dec=.5); prop('can_rusted',(.75,3.7,0),(0,0,65),1,dec=.4)
prop('painted_wooden_chair_01',(-3.2,11.9,0),(0,0,-30),1)
prop('metal_office_desk',(-3.7,12.5,0),(0,0,4),1,dec=.6)

# ---------- light ----------
def area(loc,rot,sx,sy,watt,col):
    l=bpy.data.lights.new('a','AREA'); l.shape='RECTANGLE'; l.size=sx; l.size_y=sy; l.energy=watt; l.color=col
    o=bpy.data.objects.new('a',l); o.location=loc; o.rotation_euler=[math.radians(a) for a in rot]; sc.collection.objects.link(o); o.visible_camera=False; return o
sky=(.80,.90,1.0)
for a,b,z0,z1 in WIN: area((W2+TH+.12,(a+b)/2,(z0+z1)/2+.1),(0,72,0),1.5,b-a,430,sky)       # faces -x, tipped down
area((-3.2,7.6,1.65),(-80,0,0),1.05,1.25,420,sky)      # side room window
area((.05,YB+.4,1.6),(-80,0,0),1.6,1.5,520,(.95,.97,1)) # far window
area((0,-3.6,2.0),(76,0,0),3.4,1.6,105,(.9,.95,1))        # soft light from behind the viewer
su=bpy.data.lights.new('sun','SUN'); su.energy=26; su.angle=math.radians(.8); su.color=(1,.86,.66)
so=bpy.data.objects.new('sun',su); so.rotation_euler=Vector((-.80,.42,-.62)).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(so)
pl=bpy.data.lights.new('warm','POINT'); pl.energy=110; pl.color=(1,.55,.22); pl.shadow_soft_size=.06
po=bpy.data.objects.new('warm',pl); po.location=(-3.6,10.9,2.1); sc.collection.objects.link(po)
# blockers so sun and sky only enter through openings (not exported)
sh=B('blocker')
def blk(lo,hi): sh.box(lo,hi,'wall',3,'',False)
E=W2+TH
blk((E,-4,-.1),(E+.05,2.7,3)); blk((E,4.7,-.1),(E+.05,7,3)); blk((E,9,-.1),(E+.05,11.4,3)); blk((E,13.4,-.1),(E+.05,23,3)); blk((E,-4,-.1),(E+.05,23,.95)); blk((E,-4,2.35),(E+.05,23,3.2))
blk((-6,-4,HT+.1),(3,23,HT+.2)); blk((-6,-4,-.3),(3,23,-.2)); blk((-W2-.1,-4,-.1),(-W2-.05,1.6,3)); blk((-3,-4.1,-.1),(3,-4,3)); blk((-5.8,1.4,-.1),(-5.7,23,3))
sh=sh.done(); sh.visible_camera=False
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.85,.93,1,1); w.node_tree.nodes['Background'].inputs[1].default_value=.0
sc.render.engine='CYCLES'; c=sc.cycles; c.max_bounces=8; c.diffuse_bounces=8; c.glossy_bounces=0; c.sample_clamp_indirect=6; c.use_denoising=True
sc.render.threads_mode='AUTO'
STRUCT=[wl,wr,fl,cl,t,r,p,d]
print('polys',{o.name:len(o.data.polygons) for o in STRUCT},len(props))
