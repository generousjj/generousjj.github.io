# geo.npz + atlas pages -> GLB in the window's own axes (metres, origin at the eye, -z ahead) and WebP textures
import numpy as np,json,struct,sys,os
from PIL import Image
from scipy import ndimage
d,out,q=sys.argv[1],sys.argv[2],int(sys.argv[3]); blur=float(sys.argv[4]) if len(sys.argv)>4 else 0; G=np.load(d+"/geo.npz"); eye=G["eye"]; a=float(G["yaw"])
F=np.array([np.cos(a),np.sin(a),0]);R=np.array([np.sin(a),-np.cos(a),0]);U=np.array([0,0,1.])
buf=b"";acc=[];bv=[];me=[]
def add(x,t,ct,tg,mm=False):
    global buf
    buf+=b"\0"*(-len(buf)%4); bv.append(dict(buffer=0,byteOffset=len(buf),byteLength=x.nbytes,target=tg)); buf+=x.tobytes()
    o=dict(bufferView=len(bv)-1,componentType=ct,count=len(x),type=t)
    if mm: o.update(min=x.min(0).tolist(),max=x.max(0).tolist())
    acc.append(o); return len(acc)-1
os.makedirs(out,exist_ok=True)
for p in range(int(G["n"])):
    v=G["v%d"%p]-eye; v=np.stack([v@R,v@U,-(v@F)],1).astype("f4")
    f=G["f%d"%p]; uv=G["u%d"%p].astype("f4"); ok=np.load(d+"/in%d.npy"%p); H=min(len(ok),(int(np.flatnonzero(ok.any(1)).max())//256+1)*256); uv[:,1]*=len(ok)/H; X=min(len(ok),(int(np.flatnonzero(ok.any(0)).max())//256+1)*256); uv[:,0]*=len(ok)/X; dist=np.linalg.norm(v[f].mean(1),axis=1); z=np.digitize(dist,[7,28,110])
    for k in np.unique(z):   # near and far parts separately, so that each keeps its precision when compressed
        u,ix=np.unique(f[z==k],return_inverse=True)
        me.append(dict(name="p%d_%d"%(p,k),primitives=[dict(attributes=dict(POSITION=add(v[u],"VEC3",5126,34962,True),TEXCOORD_0=add(uv[u],"VEC2",5126,34962)),indices=add(ix.astype("u4").ravel(),"SCALAR",5125,34963))]))
    im=np.array(Image.open(d+"/atlas%d.png"%p).convert("RGB"))[:H,:X]; ok=ok[:H,:X]   # a half-empty last page is cropped
    ix=ndimage.distance_transform_edt(~ok,return_distances=False,return_indices=True); im=im[tuple(ix)]
    if p==int(G.get('sky',-1)) and blur: im=np.clip(np.stack([ndimage.gaussian_filter(im[...,c].astype('f4'),blur) for c in range(3)],-1)+np.random.default_rng(0).uniform(-.5,1.5,im.shape[:2]+(1,)),0,255).astype('u1')
    sky=p==int(G.get('sky',-1)) and blur; im=Image.fromarray(im)
    if sky: im=im.resize((im.width//2,im.height//2),Image.BOX)       # smooth fog: small but barely compressed, or blocks show
    im.save(out+"/%d.webp"%p,quality=96 if sky else q,method=6)
j=json.dumps(dict(asset=dict(version="2.0"),scene=0,scenes=[dict(nodes=list(range(len(me))))],nodes=[dict(name=m["name"],mesh=i) for i,m in enumerate(me)],meshes=me,accessors=acc,bufferViews=bv,buffers=[dict(byteLength=len(buf))])).encode(); j+=b" "*(-len(j)%4); buf+=b"\0"*(-len(buf)%4)
open(d+"/raw.glb","wb").write(struct.pack("<III",0x46546C67,2,12+8+len(j)+8+len(buf))+struct.pack("<II",len(j),0x4E4F534A)+j+struct.pack("<II",len(buf),0x4E4942)+buf)
print("tris",sum(len(G["f%d"%p]) for p in range(int(G["n"]))))
