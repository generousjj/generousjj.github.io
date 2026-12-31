import bpy,numpy as np,sys,os
# denoise(light, normal) with Blender's OpenImageDenoise compositor node
def denoise(L,Nn,tmp):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; h,w=L.shape[:2]
    def im(a,n):
        i=bpy.data.images.new(n,w,h,float_buffer=True,alpha=False); i.colorspace_settings.name='Non-Color'; b=np.ones((h,w,4),'f'); b[:,:,:3]=a; i.pixels.foreach_set(b.ravel()); i.filepath_raw=tmp+n+'.exr'; i.file_format='OPEN_EXR'; i.save(); 
        j=bpy.data.images.load(tmp+n+'.exr'); j.colorspace_settings.name='Non-Color'; return j
    a,b=im(L,'dl'),im(Nn,'dn'); t=bpy.data.node_groups.new('c','CompositorNodeTree'); sc.compositing_node_group=t
    t.interface.new_socket('Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    A,B=[t.nodes.new('CompositorNodeImage') for _ in 'ab']; A.image=a;B.image=b; D=t.nodes.new('CompositorNodeDenoise'); O=t.nodes.new('NodeGroupOutput')
    t.links.new(A.outputs[0],D.inputs['Image']); t.links.new(B.outputs[0],D.inputs['Normal']); t.links.new(D.outputs[0],O.inputs[0])
    cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam
    sc.render.engine='CYCLES'; sc.cycles.samples=1; sc.render.use_compositing=True; sc.render.compositor_device='CPU'; sc.render.resolution_x=w; sc.render.resolution_y=h; sc.view_settings.view_transform='Raw'
    sc.render.image_settings.file_format='OPEN_EXR'; sc.render.image_settings.color_depth='32'; sc.render.filepath=tmp+'do.exr'; bpy.ops.render.render(write_still=True)
    r=bpy.data.images.load(tmp+'do.exr'); r.colorspace_settings.name='Non-Color'; o=np.empty(w*h*4,'f'); r.pixels.foreach_get(o); return o.reshape(h,w,4)[:,:,:3]
if __name__=='__main__':
    g=np.tile(np.linspace(0,4,512,dtype='f')[None,:,None],(256,1,3)); x=g*np.random.exponential(1,(256,512,1)).astype('f'); n=np.zeros_like(g)+[.5,.5,1]
    o=denoise(x,n,'/tmp/tst_'); print('RES noisy',abs(x-g).mean(),'clean',abs(o-g).mean(),o.mean((0,1)))
