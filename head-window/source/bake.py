import sys,os,time; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from build import *
import numpy as np
T0=time.time(); OUT=ROOT+'/bk/'
def act(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
# props: apply, unwrap, weight, join
for o in props:
    act(o); 
    if o.data.users>1: o.data=o.data.copy()
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    me=o.data; me.uv_layers[0].name='UVMap'
    while len(me.uv_layers)>1: me.uv_layers.remove(me.uv_layers[-1])
    l=me.uv_layers.new(name='bake'); me.uv_layers.active=l; me.uv_layers['UVMap'].active_render=True
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(66),island_margin=0); bpy.ops.object.mode_set(mode='OBJECT')
    n=len(me.loops); u=np.empty(n*2,'f'); me.uv_layers['bake'].data.foreach_get('uv',u); u=u.reshape(-1,2)
    a3=sum(q.area for q in me.polygons); a2=0
    for q in me.polygons:
        s=u[q.loop_start:q.loop_start+q.loop_total]; x,y=s[:,0],s[:,1]; a2+=abs(np.dot(x,np.roll(y,1))-np.dot(y,np.roll(x,1)))/2
    u*=math.sqrt(a3/max(a2,1e-9))*o['near']; me.uv_layers['bake'].data.foreach_set('uv',u.ravel())
bpy.ops.object.select_all(action='DESELECT')
for o in props: o.select_set(True)
bpy.context.view_layer.objects.active=props[0]; bpy.ops.object.join(); pr=bpy.context.view_layer.objects.active; pr.name='props'
print('props polys',len(pr.data.polygons),time.time()-T0,flush=True)
def pack(o,margin):
    act(o); o.data.uv_layers.active=o.data.uv_layers['bake']; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=False,scale=True,margin_method='FRACTION',margin=margin,shape_method='AABB'); bpy.ops.object.mode_set(mode='OBJECT')
    n=len(o.data.loops); u=np.empty(n*2,'f'); o.data.uv_layers['bake'].data.foreach_get('uv',u); print('packed',o.name,u.reshape(-1,2).min(0),u.reshape(-1,2).max(0),time.time()-T0,flush=True)
for o,m in((t,.0015),(r,.002),(p,.002),(d,.0008),(pr,.0008)): pack(o,m)
JOBS=[(wl,4096,1536),(wr,4096,1536),(fl,4096,2048),(cl,2048,1024),(t,2048,2048),(p,2048,2048),(d,2048,2048),(pr,3072,3072),(r,2048,2048)]
# export geometry with just the bake UVs
def save_geo():
    G={}
    for o,_,_ in JOBS:
        me=o.data; me.calc_loop_triangles(); L=np.empty(len(me.loop_triangles)*3,'i'); me.loop_triangles.foreach_get('loops',L)
        vi=np.empty(len(me.loops),'i'); me.loops.foreach_get('vertex_index',vi); co=np.empty(len(me.vertices)*3,'f'); me.vertices.foreach_get('co',co); co=co.reshape(-1,3)
        u=np.empty(len(me.loops)*2,'f'); me.uv_layers['bake'].data.foreach_get('uv',u); u=u.reshape(-1,2)
        G[o.name+'_p']=co[vi[L]]; G[o.name+'_u']=u[L]
    np.savez(OUT+'geo.npz',**G)
save_geo()
sc.render.threads_mode='FIXED'; sc.render.threads=4; c.use_denoising=False; c.use_adaptive_sampling=False; c.diffuse_bounces=c.max_bounces=6
def bake(o,w,h,typ,spp,tag,**k):
    im=bpy.data.images.new('b',w,h,float_buffer=True,alpha=False); im.colorspace_settings.name='Non-Color'
    for ms in o.material_slots:
        nt=ms.material.node_tree; nd=nt.nodes.get('BK') or nt.nodes.new('ShaderNodeTexImage'); nd.name='BK'; nd.image=im; nt.nodes.active=nd; nd.select=True
    act(o); o.data.uv_layers.active=o.data.uv_layers['bake']; c.samples=spp
    bpy.ops.object.bake(type=typ,margin=6,use_clear=True,**k)
    a=np.empty(w*h*4,'f'); im.pixels.foreach_get(a); np.save(OUT+f'{o.name}_{tag}.npy',a.reshape(h,w,4)[:,:,:3].astype('f2')); bpy.data.images.remove(im)
    print('baked',o.name,tag,w,h,round(time.time()-T0),flush=True)

for o,w,h in JOBS:
    bake(o,w,h,'DIFFUSE',2,'col',pass_filter={'COLOR'})
    bake(o,w//2,h//2,'NORMAL',2,'nor')
nt=MATS[MI['floor']].node_tree; e=[n for n in nt.nodes if n.label=='pud'][0]; out=[n for n in nt.nodes if n.type=='OUTPUT_MATERIAL'][0]; nt.links.new(e.outputs[0],out.inputs[0])
bake(fl,2048,1024,'EMIT',2,'pud')
def img(a,n,cs):
    h,w=a.shape[:2]; im=bpy.data.images.new(n,w,h,float_buffer=True,alpha=False); im.colorspace_settings.name='Non-Color'; b=np.ones((h,w,4),'f'); b[:,:,:3]=a; im.pixels.foreach_set(b.ravel()); im.pack(); return im
for o,w,h in JOBS:
    m=bpy.data.materials.new('S_'+o.name); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); L=nt.links
    out=nt.nodes.new('ShaderNodeOutputMaterial'); D=nt.nodes.new('ShaderNodeBsdfDiffuse'); L.new(D.outputs[0],out.inputs[0]); uv=nt.nodes.new('ShaderNodeUVMap'); uv.uv_map='bake'
    A=nt.nodes.new('ShaderNodeTexImage'); A.image=img(np.load(OUT+o.name+'_col.npy')[::2,::2],o.name+'c',0); B_=nt.nodes.new('ShaderNodeTexImage'); B_.image=img(np.load(OUT+o.name+'_nor.npy'),o.name+'n',0)
    nm=nt.nodes.new('ShaderNodeNormalMap'); nm.uv_map='bake'; L.new(uv.outputs[0],A.inputs[0]); L.new(uv.outputs[0],B_.inputs[0]); L.new(A.outputs[0],D.inputs[0]); L.new(B_.outputs[0],nm.inputs['Color']); L.new(nm.outputs[0],D.inputs['Normal'])
    o.data.materials.clear(); o.data.materials.append(m)
    o.data.polygons.foreach_set('material_index',np.zeros(len(o.data.polygons),'i'))
print('simplified',round(time.time()-T0),flush=True)
for o,w,h in JOBS: bake(o,w//2,h//2,'DIFFUSE',32,'light',pass_filter={'DIRECT','INDIRECT'})
print('ALLDONE',round(time.time()-T0),flush=True)
