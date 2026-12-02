"""Independent arbitrary-normal spot check of door, service-window and tower geometry."""
from scan import *
from fix import patch
from collections import defaultdict
our=C.CDLL(str(D/'allplanes.so'));fn=our.oriented
fn.argtypes=[A(dtype='d',flags='C'),C.c_int,C.c_int,A(dtype='i'),A(dtype='i'),A(dtype='d'),A(dtype='d')]
def oriented(x):
    size=32768
    while True:
        aa,bb=[np.empty(size,'i') for _ in range(2)]
        ar,dy=[np.empty(size,'d') for _ in range(2)]
        n=fn(np.ascontiguousarray(x),len(x),size,aa,bb,ar,dy)
        if n<=size:return aa[:n],bb[:n],ar[:n],dy[:n]
        size=n
def run(key):
    d,b=load(BASE/(key+'.glb'));d,b=patch(d,b,key);xyz,t,lo,s=triangles(d,b);aa,bb,ar,dy=oriented(xyz);pairs=defaultdict(lambda:[0,0,999,-999]);maxs=[]
    for a,b,area,delta in zip(aa,bb,ar,dy):
        names=sorted((s[t[a]][3],s[t[b]][3]));item=pairs[(('coincident' if delta<.0003 else 'near'),*names)];item[0]+=1;item[1]+=float(area);item[2]=min(item[2],float(delta));item[3]=max(item[3],float(delta))
    return key,dict(triangles=len(xyz),pairs=[[k,a,b,v[0],round(v[1],5),round(v[2],7),round(v[3],7)] for (k,a,b),v in sorted(pairs.items(),key=lambda x:-x[1][1])])
if __name__=='__main__':
    keys=['R03/stacker/flex_stacker_gen1','R03/stacker/flex_stacker_labware_shuttle','R03/windows/flex_stacker_right_lower_window','R03/windows/flex_stacker_window_access_cover','R03/chute/flex_waste_chute_front_half_panel','R03/robot/flex_robot_base_deck_rim_r02','R05/room/door','R05/room/daylight_window']
    with ProcessPoolExecutor(3) as pool:r=dict(pool.map(run,keys))
    (D/'panel_audit.json').write_text(json.dumps(r,indent=1));print('oblique/vertical/inverted samples',len(r),sum(v['triangles'] for v in r.values()))
