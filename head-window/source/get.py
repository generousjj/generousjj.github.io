import subprocess,concurrent.futures as c,os
T="dirty_concrete painted_concrete worn_mossy_plasterwall cracked_concrete_wall damaged_plaster concrete_floor_damaged_01 concrete_debris rusty_metal_02 rusty_metal_04 green_metal_rust damaged_concrete_floor".split()
M="hanging_industrial_lamp caged_hanging_light old_bed_frame metal_trash_can SchoolChair_01 Television_01 can_rusted tool_cart cardboard_box_01 power_box_01 painted_wooden_chair_01 trashbag korean_fire_extinguisher_01 mounted_fluorescent_lights wooden_bucket_01 metal_office_desk".split()
import glob;J=[]
for f in glob.glob('*.tsv'):
    for l in open(f):
        p=l.split('\t')[0];s=p.split('/')
        if (s[0] in T and s[1:2]==['2k'] and any(k in s[-1] for k in('_diff_','_disp_','_nor_gl_'))) or (s[0] in M and s[1:2]==['1k']): J.append((f[:-4],p))
def g(j):
    os.makedirs('a/'+os.path.dirname(j[1]),exist_ok=True)
    return subprocess.run(['curl','-sfL','--retry','3','-o','a/'+j[1],f'https://raw.githubusercontent.com/zuujis-cc0/polyhaven-{j[0]}/HEAD/{j[1]}']).returncode,j
with c.ThreadPoolExecutor(12) as e: print(len(J),[r for r in e.map(g,J) if r[0]])
from PIL import Image
S=Image.new('RGB',(1600,1200))
for i,t in enumerate(T):
    im=Image.open(glob.glob(f'a/{t}/2k/*_diff_*')[0]).convert('RGB').resize((400,400));S.paste(im,(i%4*400,i//4*400))
S.save('../flat.jpg')
