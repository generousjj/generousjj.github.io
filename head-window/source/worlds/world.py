"""Turns any Blender scene into a light, textured mesh for the window page.
   python world.py scene.blend out_dir config.json geo|render
geo: keep only what can be seen from around the chosen eye point, unwrap it, and record the 3D point under every texel.
render: a custom Cycles camera fires each texel's rays at that point from the eye, so every material and light is the artist's own."""
import bpy, sys, json, os, ctypes, time
import numpy as np
T0=time.time()
def log(*a): print('%5.0fs'%(time.time()-T0),*a,flush=True)
here=os.path.dirname(os.path.abspath(__file__))
blend,out,cfg,stage=sys.argv[-4:]
C=dict(scene=None,eye=None,yaw=None,frame=None,box=[.8,.45,.8],back=.6,fov=[62,48],skip=[],skipobj=[],tris=260000,pages=2,size=4096,spp=48,exposure=0,rays=16,sky=300,dist=1e9)
C.update(json.load(open(cfg)))     # unit: scene units per real metre
if C.get('air'): C['air']=[[x*C.get('unit',1) for x in o] for o in C['air']]
os.makedirs(out,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=blend,load_ui=False,use_scripts=False)
S=bpy.data.scenes[C['scene']] if C['scene'] else bpy.context.scene
bpy.context.window_manager  # background
if bpy.context.window: bpy.context.window.scene=S
assert bpy.context.scene==S
if C['frame'] is not None: S.frame_set(C['frame'])
if C.get('unhide'):
    def un(l):
        l.exclude=False;l.hide_viewport=False;l.collection.hide_render=False;l.collection.hide_viewport=False
        for c in l.children: un(c)
    for v in S.view_layers: un(v.layer_collection)
    for o in S.objects: o.hide_render=False;o.hide_viewport=False
cam=S.camera.matrix_world
eye=np.array(C['eye'] if C['eye'] else cam.translation[:],float)
if C['yaw'] is None:
    f=-np.array(cam.col[2][:3]); C['yaw']=float(np.degrees(np.arctan2(f[1],f[0])))
yaw=np.radians(C['yaw']); F=np.array([np.cos(yaw),np.sin(yaw),0]); R=np.array([np.sin(yaw),-np.cos(yaw),0]); U=np.array([0,0,1.])
W=C['size']

def weld(v,t):
    k=np.round(v/max(1e-9,np.ptp(v,axis=0).max())*2e5).astype(np.int64)
    _,f,inv=np.unique(k,axis=0,return_index=True,return_inverse=True); t=inv.reshape(-1)[t]
    return v[f],t[(t[:,0]!=t[:,1])&(t[:,1]!=t[:,2])&(t[:,2]!=t[:,0])]
def points(v,t,n,rng):
    a=np.linalg.norm(np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]),axis=1)
    if a.sum()<=0: return v[:0]
    i=rng.choice(len(t),n,p=a/a.sum()); r=rng.random((n,2)); f=r.sum(1)>1; r[f]=1-r[f]
    return v[t[i,0]]+r[:,:1]*(v[t[i,1]]-v[t[i,0]])+r[:,1:]*(v[t[i,2]]-v[t[i,0]])
def collapse(v,t,g):
    import bpy
    me=bpy.data.meshes.new('thin'); me.from_pydata(v.tolist(),[],t.tolist()); o=bpy.data.objects.new('thin',me); sc=bpy.data.scenes['thin'] if 'thin' in bpy.data.scenes else bpy.data.scenes.new('thin'); sc.collection.objects.link(o)
    m=o.modifiers.new('d','DECIMATE'); m.ratio=g/len(t); m.use_collapse_triangulate=True
    sc.view_layers[0].update(); e=o.evaluated_get(sc.view_layers[0].depsgraph).to_mesh()
    a=np.empty(len(e.vertices)*3); e.vertices.foreach_get('co',a); e.calc_loop_triangles(); b=np.empty(len(e.loop_triangles)*3,np.int32); e.loop_triangles.foreach_get('vertices',b)
    bpy.data.objects.remove(o); bpy.data.meshes.remove(me); return a.reshape(-1,3),b.reshape(-1,3)
def thin(v,t,goal,tol,n=500):
    """Fewest triangles, from goal up, whose surface stays within tol of the original both ways."""
    from mathutils.bvhtree import BVHTree
    v,t=weld(v,t); rng=np.random.default_rng(0)
    if len(t)<=goal*1.15: return v,t
    tree=lambda v,t: BVHTree.FromPolygons(v.tolist(),t.tolist())
    far=lambda b,p: np.percentile([b.find_nearest(q)[3] or 0 for q in p.tolist()],98.5)
    A=tree(v,t); P=points(v,t,n,rng)
    while goal<len(t)*.8:
        v2,t2=collapse(v,t,goal)
        if len(t2) and max(far(A,points(v2,t2,n,rng)),far(tree(v2,t2),P))<tol: return v2,t2
        goal*=1.8
    return v,t

def geo():
    from embreex import rtcore_scene as rtcs
    from embreex.mesh_construction import TriangleMesh
    import xatlas
    dg=bpy.context.evaluated_depsgraph_get(); dg.update()
    clear={}
    def see_through(m):
        """Glass and the like is left out; what is behind it is drawn instead."""
        if m is None: return False
        if m.name in clear: return clear[m.name]
        r=any(k.lower() in m.name.lower() for k in C['skip'])
        if not r and m.node_tree:
            o=next((n for n in m.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None)
            todo=[l.from_node for l in o.inputs['Surface'].links] if o else []
            kinds=set()
            while todo:
                n=todo.pop()
                if n.type in('MIX_SHADER','ADD_SHADER'): todo+=[l.from_node for i in n.inputs if i.type=='SHADER' for l in i.links]
                elif n.type=='BSDF_PRINCIPLED': kinds.add('GLASS' if n.inputs['Transmission Weight'].default_value>.5 else 'P')
                elif n.type=='GROUP': kinds.add('P')
                else: kinds.add(n.type)
            r=bool(kinds) and kinds<={'BSDF_GLASS','BSDF_TRANSPARENT','BSDF_REFRACTION','GLASS','BSDF_GLOSSY'} and kinds!={'BSDF_GLOSSY'}
        if any(k.lower() in m.name.lower() for k in C.get('keep',[])): r=False
        clear[m.name]=r; return r
    cache={}; V=[];I=[];off=0;tags=[];names=[]
    for i in dg.object_instances:
        ob=i.object
        if not i.show_self or ob.type not in('MESH','CURVE','SURFACE','FONT') or ob.hide_render: continue
        if ob.display_type in('BOUNDS','WIRE') and ob.type=='MESH' and ob.hide_render: continue
        if any(k.lower() in ob.name.lower() for k in C['skipobj']): continue
        if i.is_instance and i.particle_system and C.get('noparticles'): continue
        key=(ob.name,ob.type)
        if key not in cache:
            try: me=ob.to_mesh()
            except RuntimeError: me=None
            if me is None or not len(me.polygons): cache[key]=None; 
            else:
                me.calc_loop_triangles()
                v=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get('co',v)
                t=np.empty(len(me.loop_triangles)*3,np.int32); me.loop_triangles.foreach_get('vertices',t)
                mi=np.empty(len(me.loop_triangles),np.int32); me.loop_triangles.foreach_get('material_index',mi)
                ms=[see_through(s.material) for s in ob.material_slots] or [False]
                keep=~np.array(ms)[np.clip(mi,0,len(ms)-1)]
                cache[key]=(v.reshape(-1,3),t.reshape(-1,3)[keep])
                ob.to_mesh_clear()
        if cache[key] is None or not len(cache[key][1]): continue
        v,t=cache[key]; M=np.array(i.matrix_world)
        w=v@M[:3,:3].T+M[:3,3]
        c=(w.min(0)+w.max(0))/2; r=np.linalg.norm(w.max(0)-w.min(0))/2
        d=c-eye
        if d@F<-r-1 or np.linalg.norm(d)-r>C['dist']: continue
        V.append(w.astype(np.float32)); I.append(t+off); tags.append(np.full(len(t),len(names),np.int32)); names.append(ob.name); off+=len(v)
    V=np.concatenate(V);I=np.concatenate(I);tag=np.concatenate(tags)
    log('see-through',[k for k,x in clear.items() if x]); log('scene',len(names),'objects',len(I),'triangles')
    def seen(V,I,rounds):
        sc=rtcs.EmbreeScene(); TriangleMesh(sc,V[I].astype(np.float32))
        rng=np.random.default_rng(1); hit=np.zeros(len(I),bool); u_=C.get('unit',1); b=[x*u_ for x in C['box']]
        for k in range(rounds):
            n=1_000_000
            e=eye+(rng.uniform(-1,1,(n,1))*b[0])*R+(rng.uniform(-1,1,(n,1))*b[1])*U+(rng.uniform(-C['back']*u_,b[2],(n,1)))*F
            tx,ty=np.tan(np.radians(C['fov']))
            # even over angle, so the sides get as many rays as the middle
            ax=np.radians(rng.uniform(-C['fov'][0],C['fov'][0],n)); ay=np.radians(rng.uniform(-C['fov'][1],C['fov'][1],n))
            d=F+np.tan(ax)[:,None]*R+(np.tan(ay)/np.cos(ax))[:,None]*U; d/=np.linalg.norm(d,axis=1)[:,None]
            if k%3==2: # 'fit view' looks from further back, through a wide opening 1.5 m ahead
                e=eye+u_*(-rng.uniform(.3,4,(n,1))*F+rng.uniform(-1.6,1.6,(n,1))*R+rng.uniform(-.9,.9,(n,1))*U)
                t=eye+u_*(1.5*F+rng.uniform(-1.3,1.3,(n,1))*R+rng.uniform(-.9,.9,(n,1))*U); d=t-e; d/=np.linalg.norm(d,axis=1)[:,None]; e=t
            q=sc.run(e.astype(np.float32),d.astype(np.float32),query='INTERSECT'); q=q[q>=0]; hit[q]=True
        return hit
    hit=seen(V,I,C['rays'])
    log('seen',hit.sum())
    vs=np.zeros(len(V),bool); vs[I[hit]]=True; hit|=vs[I].any(1)
    log('with neighbours',hit.sum())
    I=I[hit];tag=tag[hit]
    # thin out dense objects, most where they are far away or tiny
    parts=[]
    order=np.argsort(tag,kind='stable');I=I[order];tag=tag[order]
    cut=np.flatnonzero(np.diff(tag))+1
    objs=[]
    for t in np.split(I,cut):
        u,inv=np.unique(t,return_inverse=True); v=V[u]; t=inv.reshape(-1,3)
        a=.5*np.linalg.norm(np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]),axis=1).sum()
        dist=max(.5,np.linalg.norm(np.clip(eye,v.min(0),v.max(0))-eye))
        objs.append((v,t,a/dist**2))
    if sum(len(t) for _,t,_ in objs)>C['tris']:
        lo,hi=1e1,1e9
        for _ in range(50):
            m=(lo*hi)**.5
            lo,hi=((m,hi) if sum(min(len(t),max(24,m*s)) for _,t,s in objs)<C['tris'] else (lo,m))
        objs=[(*thin(v,t,max(24,lo*s),C.get('tol',.0009)*max(.5,np.linalg.norm(np.clip(eye,v.min(0),v.max(0))-eye))),s) for v,t,s in objs]
    off=0;VV=[];II=[]
    for v,t,_ in objs: VV.append(v);II.append(t+off);off+=len(v)
    V=np.concatenate(VV).astype(float);I=np.concatenate(II).astype(np.int64)
    log('thinned',len(I))
    # a distant dome carries the sky
    if C['sky']:
        nu,nv=64,32;uu=np.radians(np.linspace(-95,95,nu+1));vv=np.radians(np.linspace(-60,88,nv+1))
        g=np.array([[F*np.cos(y)*np.cos(x)+R*np.cos(y)*np.sin(x)+U*np.sin(y) for x in uu] for y in vv]).reshape(-1,3)*C['sky']+eye
        q=np.arange(nu*nv);a=q//nu*(nu+1)+q%nu;t=np.concatenate([np.c_[a,a+1,a+nu+2],np.c_[a,a+nu+2,a+nu+1]])
        skyV,skyI=g,t
    # split big triangles until each is small compared with its distance
    for it in range(14):
        E=np.sort(np.stack([I[:,[0,1]],I[:,[1,2]],I[:,[2,0]]],1),axis=2)
        key=E[...,0]*len(V)+E[...,1]; uq,inv=np.unique(key,return_inverse=True); inv=inv.reshape(-1,3)
        e=np.stack([uq//len(V),uq%len(V)],1); mid=(V[e[:,0]]+V[e[:,1]])/2
        L=np.linalg.norm(V[e[:,0]]-V[e[:,1]],axis=1); D=np.maximum(np.linalg.norm(mid-eye,axis=1),.6)
        sp=L>.3*D
        if not sp.any(): break
        idx=np.full(len(uq),-1,np.int64); idx[sp]=len(V)+np.arange(sp.sum()); V=np.concatenate([V,mid[sp]])
        m=idx[inv]; res=[I[(m<0).all(1)]]
        t=I[(m>=0).any(1)];m=m[(m>=0).any(1)];c=(m>=0).sum(1)
        for n in(1,2,3):
            A=t[c==n];M=m[c==n]
            if not len(A): continue
            if n<3: # rotate so that the split edge (1) or the unsplit edge (2) comes first
                r=np.argmax((M>=0) if n==1 else (M<0),axis=1); ix=(r[:,None]+np.arange(3))%3
                A=np.take_along_axis(A,ix,1);M=np.take_along_axis(M,ix,1)
            a,b_,c_=A.T; x,y,z=M.T
            if n==1: res+=[np.c_[a,x,c_],np.c_[x,b_,c_]]
            elif n==2: res+=[np.c_[a,b_,y],np.c_[a,y,z],np.c_[z,y,c_]]
            else: res+=[np.c_[a,x,z],np.c_[x,b_,y],np.c_[z,y,c_],np.c_[x,y,z]]
        I=np.concatenate(res)
    log('split',len(I))
    hit=seen(V,I,C['rays']*2); vs=np.zeros(len(V),bool); vs[I[hit]]=True; near=vs[I].sum(1)>=2; small=np.linalg.norm(np.ptp(V[I],axis=1),axis=1)<.06*np.linalg.norm(V[I].mean(1)-eye,axis=1)
    I=I[hit|(near&small)]; log('still seen',len(I))
    # texture detail falls off with distance: unwrap shells of similar distance at matching scales
    cen=V[I].mean(1); D=np.maximum(np.linalg.norm(cen-eye,axis=1),.9); sh=np.floor(np.log(D)/np.log(1.6)).astype(int)
    # and with the angle from straight ahead, where nobody looks as closely
    th=np.degrees(np.arccos(np.clip((cen-eye)@F/np.linalg.norm(cen-eye,axis=1),-1,1))); ring=np.digitize(th,[20,32,48]); sh=sh*4+ring; weight=[1,.62,.4,.25]
    groups=[]
    for s in np.unique(sh):
        t=I[sh==s]; u,inv=np.unique(t,return_inverse=True); groups.append((V[u],inv.reshape(-1,3),1.6**(s//4+.5)/weight[s%4]))
    co=xatlas.ChartOptions(); co.max_iterations=1; co.max_cost=3.
    po=xatlas.PackOptions(); po.padding=5; po.bilinear=True; po.resolution=W; po.max_chart_size=W-16; po.bruteForce=False
    area=sum(.5*np.linalg.norm(np.cross((v[t[:,1]]-v[t[:,0]])/k,(v[t[:,2]]-v[t[:,0]])/k),axis=1).sum() for v,t,k in groups)
    den=(W*W*C['pages']*C.get('fill',.62)/area)**.5
    for _ in range(6):                      # as detailed as fits in the allowed number of pages
        at=xatlas.Atlas()
        for v,t,k in groups: at.add_mesh(((v-eye)/k).astype(np.float32),t.astype(np.uint32))
        po.texels_per_unit=float(den); at.generate(co,po)
        if at.atlas_count<=C['pages']: break
        den*=.95
    log('atlas',at.atlas_count,at.width,at.height,'charts',at.chart_count,'texels/rad %.0f'%den,'use',[round(at.get_utilization(i),2) for i in range(at.atlas_count)])
    lib=ctypes.CDLL(os.path.join(here,'rast.so')); fp=ctypes.POINTER(ctypes.c_float)
    pages=[[] for _ in range(at.atlas_count)]
    for g,(v,t,k) in enumerate(groups):
        vm,ix,uv=at.get_mesh(g); pg=at.get_mesh_vertex_assignment(g)[0]
        pages_of=np.zeros(len(vm),int) if pg is None else np.asarray(pg)
        for p in range(at.atlas_count):
            f=ix[pages_of[ix[:,0]]==p]
            if len(f): pages[p].append((v[vm],uv,f))
    save={}
    if C['sky']: pages.append(None)          # the sky is one seamless piece on a small page of its own
    for p,L in enumerate(pages):
        pos=np.full((W*W,3),np.nan,np.float32);best=np.full(W*W,1e9,np.float32);o=0;vv=[];uu=[];ff=[]
        for v,uv,f in L or []:
            used,inv=np.unique(f,return_inverse=True); f2=inv.reshape(-1,3); vv.append(v[used]);uu.append(uv[used]*[at.width,at.height]);ff.append(f2+o);o+=len(used)
        if L is None:
            g=np.stack(np.meshgrid(np.linspace(0,W//2,nu+1),np.linspace(W//4,0,nv+1)),-1).reshape(-1,2)
            vv,uu,ff=[skyV],[g],[skyI]
        vv=np.concatenate(vv);uu=np.concatenate(uu);ff=np.concatenate(ff)
        a=np.ascontiguousarray(uu[ff].reshape(-1),np.float32);q=np.ascontiguousarray(vv[ff].reshape(-1),np.float32)
        lib.rast(len(ff),a.ctypes.data_as(fp),q.ctypes.data_as(fp),W,ctypes.c_float(4.),pos.ctypes.data_as(fp),best.ctypes.data_as(fp))
        ok=best<1e8; core=best<=.5; log('page',p,len(ff),'tris','filled %.2f'%ok.mean())
        img=np.zeros((W,W,4),np.float32); P=pos.reshape(W,W,3); img[...,:3]=np.nan_to_num(P); img[...,3]=ok.reshape(W,W)
        if C.get('air'):  # fog between eye and surface: fire from the first of these eye points that can see the texel
            sc=rtcs.EmbreeScene(); TriangleMesh(sc,V[I].astype(np.float32)); todo=np.flatnonzero(ok); al=ok.astype(np.float32)
            for e,o in enumerate(C['air']):
                x=eye+o[0]*R+o[1]*U+o[2]*F; left=[]
                for q in np.array_split(todo,max(1,len(todo)//1000000)):
                    if not len(q): continue
                    d=pos[q]-x; Lq=np.linalg.norm(d,axis=1); d/=Lq[:,None]
                    h=sc.run(np.broadcast_to(x,d.shape).astype(np.float32).copy(),d.astype(np.float32),query='DISTANCE')
                    v=h>=Lq*.985-.01; al[q[v]]=2+e; left.append(q[~v])
                todo=np.concatenate(left) if left else todo
            img[...,3]=al.reshape(W,W); log('unseen from every eye point %.2f'%(len(todo)/ok.sum()))
        im=bpy.data.images.new('p%d'%p,W,W,alpha=True,float_buffer=True); im.colorspace_settings.name='Non-Color'; im.alpha_mode='CHANNEL_PACKED'
        im.pixels.foreach_set(img.reshape(-1)); im.filepath_raw=os.path.join(out,'pos%d.exr'%p); im.file_format='OPEN_EXR'; im.save()
        np.save(os.path.join(out,'in%d.npy'%p),core.reshape(W,W))
        if L is None: save['sky']=p
        save.update({'v%d'%p:vv,'u%d'%p:uu/W,'f%d'%p:ff})
    np.savez(os.path.join(out,'geo.npz'),eye=eye,yaw=yaw,n=len(pages),**save)
    log('done geo')

OSL='''
shader camera(output point position=0.0,output vector direction=0.0,output color throughput=1.0){
  point r=camera_shader_raster_position(); string file="@F"; float ex=@X, ey=@Y, ez=@Z;
  float a=0; float tu=r.x, tv=1-r.y;
  color c=texture(file,tu,tv,"interp","closest","alpha",a,"wrap","clamp");
  if(a<0.5){throughput=0;direction=vector(0,0,1);return;}
  float a2=0; color s=texture(file,tu,tv,"interp","linear","alpha",a2,"wrap","clamp");
  if(fabs(a2-a)<0.001 && distance(point(s),point(c))<0.02*distance(point(c),point(ex,ey,ez))) c=s;
  point E=point(ex,ey,ez); @A
  point p=point(c); vector d=p-E; float L=length(d); d/=L;
  float back=min(max(@B,@B*L*0.3),0.5*L); if(L>@S*0.97) back=L-@D; if(a>1.5) back=L-0.02; p-=d*back;
  position=point(p.x,p.y,-p.z); direction=vector(d.x,d.y,-d.z);
}'''

def render():
    g=np.load(os.path.join(out,'geo.npz'))
    for p in range(int(g['n'])):
        if C.get('only') is not None and p!=C['only']: continue
        cd=bpy.data.cameras.new('atlas'); co=bpy.data.objects.new('atlas',cd); S.collection.objects.link(co); S.camera=co
        cd.type='CUSTOM'; cd.clip_start=1e-4; cd.clip_end=1e5
        src=OSL.replace('@F',os.path.abspath(os.path.join(out,'pos%d.exr'%p)))
        src=src.replace('@B',repr(float(C.get('lift',.005)))).replace('@S',repr(float(C['sky'] or 1e9))).replace('@D',repr(float(C.get('skyfrom',C['sky']*.99))))
        a_=np.radians(float(g['yaw'])*180/np.pi); f_=np.array([np.cos(a_),np.sin(a_),0]); r_=np.array([np.sin(a_),-np.cos(a_),0])
        src=src.replace('@A',' '.join('if(a>%.1f) E=point(%r,%r,%r);'%(1.5+e,*map(float,g['eye']+o[0]*r_+o[1]*np.array([0,0,1.])+o[2]*f_)) for e,o in enumerate(C.get('air') or [])))
        for k,x in zip('XYZ',g['eye']): src=src.replace('@'+k,repr(float(x)))
        tx=bpy.data.texts.new('atlas.osl'); tx.write(src); cd.custom_mode='INTERNAL'
        from cycles import osl
        ok,_,code,h=osl.update_internal_script(lambda *a:print(*a),tx); cd.custom_bytecode=code; cd.custom_bytecode_hash=h
        S.render.engine='CYCLES'
        r=S.render; r.resolution_x=r.resolution_y=W; r.resolution_percentage=100; r.use_border=False; r.film_transparent=False; r.use_motion_blur=False
        y=S.cycles; y.device='CPU'; y.samples=C['spp']; y.use_adaptive_sampling=True; y.adaptive_threshold=C.get("noise",.05); y.use_denoising=True; y.denoiser='OPENIMAGEDENOISE'; y.denoising_input_passes='RGB_ALBEDO_NORMAL'; y.denoising_prefilter='FAST'
        y.sample_clamp_indirect=y.sample_clamp_indirect or 8; y.pixel_filter_type='BOX' if hasattr(y,'pixel_filter_type') else None; y.time_limit=C.get('limit',0); y.use_auto_tile=False; S.cycles.shading_system=C.get("osl",False)
        main=S.view_layers[0]; log('layers',[(l.name,l.use,[q for q in dir(l) if q.startswith('use_pass_') and getattr(l,q)]) for l in S.view_layers])
        for l in S.view_layers:               # extra layers and passes cost gigabytes at this size
            l.use=l==main
            for q in dir(l):
                if q.startswith('use_pass_') and q!='use_pass_combined': setattr(l,q,False)
            for q in dir(l.cycles):
                if q.startswith('use_pass_') or q=='denoising_store_passes' or q=='pass_debug_sample_count': setattr(l.cycles,q,False)
            while l.aovs: l.aovs.remove(l.aovs[0])
        r.use_compositing=False; r.use_sequencer=False; r.threads_mode='AUTO'
        for k,x in C.get('cycles',{}).items(): setattr(y,k,x)
        f=r.image_settings; f.media_type='IMAGE'; f.file_format='OPEN_EXR'; f.color_depth='16'; r.filepath=os.path.join(out,'atlas%d.exr'%p)
        bpy.ops.render.render(write_still=True,scene=S.name)
        log('rendered page',p)
def tone():
    """Linear atlas pages to display colours, through the scene's own look."""
    for k,x in C.get('view',{}).items(): setattr(S.view_settings,k,x)
    S.view_settings.exposure+=C['exposure']
    f=S.render.image_settings; f.media_type='IMAGE'; f.file_format='PNG'; f.color_mode='RGB'; f.color_depth='8'
    for p in range(int(np.load(os.path.join(out,'geo.npz'))['n'])):
        im=bpy.data.images.load(os.path.join(out,'atlas%d.exr'%p)); im.save_render(os.path.join(out,'atlas%d.png'%p),scene=S); bpy.data.images.remove(im)
dict(geo=geo,render=render,tone=tone)[stage]()
