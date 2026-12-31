# geo.npz (blender axes) -> GLB with positions and the baked UVs only
import numpy as np,json,struct,sys
G=np.load(sys.argv[1]); names=[k[:-2] for k in G if k.endswith('_p')]; buf=b'';acc=[];bv=[];me=[];nd=[]
def add(a,t,ct,tg,mm=False):
    global buf
    buf+=b'\0'*(-len(buf)%4); bv.append(dict(buffer=0,byteOffset=len(buf),byteLength=a.nbytes,target=tg)); buf+=a.tobytes()
    d=dict(bufferView=len(bv)-1,componentType=ct,count=len(a),type=t)
    if mm: d.update(min=a.min(0).tolist(),max=a.max(0).tolist())
    acc.append(d); return len(acc)-1
for n in names:
    p=G[n+'_p'][:,[0,2,1]]*np.array([1,1,-1],'f'); v=np.round(np.hstack([p,G[n+'_u']]),6).astype('f4')
    u,i=np.unique(v,axis=0,return_inverse=True); i=i.ravel().astype('u4')
    me.append(dict(name=n,primitives=[dict(attributes=dict(POSITION=add(u[:,:3].copy(),'VEC3',5126,34962,True),TEXCOORD_0=add(u[:,3:].copy(),'VEC2',5126,34962)),indices=add(i,'SCALAR',5125,34963))])); nd.append(dict(name=n,mesh=len(me)-1)); print(n,len(u),len(i)//3)
j=json.dumps(dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=list(range(len(nd))))],nodes=nd,meshes=me,accessors=acc,bufferViews=bv,buffers=[dict(byteLength=len(buf))])).encode(); j+=b' '*(-len(j)%4); buf+=b'\0'*(-len(buf)%4)
open(sys.argv[2],'wb').write(struct.pack('<III',0x46546C67,2,12+8+len(j)+8+len(buf))+struct.pack('<II',len(j),0x4E4F534A)+j+struct.pack('<II',len(buf),0x4E4942)+buf)
