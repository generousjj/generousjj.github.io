import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bpy,numpy as np
from dn import denoise
from PIL import Image
S=os.path.dirname(os.path.abspath(__file__))+'/bk/'; OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../models/corridor/')
EXP=float(os.environ.get('EXP','1.1'))
def half(a): h,w=a.shape[:2]; return a[:h//2*2,:w//2*2].reshape(h//2,2,w//2,2,-1).mean((1,3))
def up(a,h,w):
    return np.stack([np.asarray(Image.fromarray(a[:,:,i].astype('f')).resize((w,h),Image.BICUBIC)) for i in range(a.shape[2])],2)
def fill(a,m):   # spread colours into unused texels so mip-maps don't darken the seams
    if min(a.shape[:2])<4 or m.all(): return a
    w=half(m[:,:,None].astype('f')); p=half(a*m[:,:,None])/np.maximum(w,1e-6); q=fill(p,w[:,:,0]>0); q=np.repeat(np.repeat(q,2,0),2,1)
    return np.where(m[:,:,None],a,q[:a.shape[0],:a.shape[1]])
for n in sys.argv[1:]:
    c=np.load(S+n+'_col.npy').astype('f'); l=np.load(S+n+'_light.npy').astype('f'); nn=np.load(S+n+'_nor.npy').astype('f'); h,w=c.shape[:2]
    m=nn.sum(2)>.05; l=np.minimum(l,60); d=np.maximum(denoise(fill(l,m),fill(nn,m)*2-1,S+n+'_t'),0)
    x=np.maximum(up(d,h,w),0)*fill(c,np.asarray(Image.fromarray(m).resize((w,h),0)))*EXP
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGB'
    i=bpy.data.images.new('o',w,h,float_buffer=True,alpha=False); b=np.ones((h,w,4),'f'); b[:,:,:3]=x; i.pixels.foreach_set(b.ravel()); i.save_render(S+n+'.png',scene=sc)
    Image.open(S+n+'.png').convert('RGB').save(OUT+n+'.webp',quality=82,method=5); print('OK',n,w,h,os.path.getsize(OUT+n+'.webp')//1000,'KB',flush=True)
