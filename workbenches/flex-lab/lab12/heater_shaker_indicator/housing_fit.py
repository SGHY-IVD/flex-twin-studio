"""Register the nameplate-side stationary enclosure to the short caddy rail (mm)."""
import numpy as np

from shaker_glb import values, worlds
from frame_surface import split, stream

# The ports, lower fixing tab, foot, hinge bosses and moving mechanism each
# have their own mechanical registration. Only the enclosure skin moves.
END_SETBACK = 2.8
ENCLOSURE = {
    'FRONT_CASE_PANEL_MESH', 'REAR_CASE_PANEL_MESH', 'UPPER_CASE_MESH',
    'SHAKER_LABEL_ENDCAP', 'HS1_END_IDENTIFICATION', 'SHAKER_WINDOW_LIGHT_BAFFLE',
    'FASCIA_FASTENER_03_MESH', 'FASCIA_FASTENER_04_MESH',
    'FASCIA_SOCKET_03_MESH', 'FASCIA_SOCKET_04_MESH',
}


def align(doc, data):
    binary=bytearray(data)
    world=worlds(doc)
    for i,node in enumerate(doc['nodes']):
        if node['name'] not in ENCLOSURE:
            continue
        basis=world[i][:3,:3]
        inverse=np.linalg.inv(basis)
        for primitive in doc['meshes'][node['mesh']]['primitives']:
            attr=primitive['attributes']
            keys=list(attr)
            arrays=[values(doc,data,attr[key]).astype(float) for key in keys]
            cuts=np.cumsum([v.shape[1] for v in arrays])[:-1]
            pi,ni=keys.index('POSITION'),keys.index('NORMAL')
            xyz=(arrays[pi]@basis.T+world[i][:3,3])*1000
            # Form a lower return immediately below the label. The carrier
            # locator tab, foot and the port-side mounting land stay seated.
            u=(xyz[:,0]-96.)/24.
            v=(xyz[:,1]+32.35)/2.25
            rows=np.column_stack((u,v,u-v,*arrays))
            faces=values(doc,data,primitive['indices']).reshape(-1,3)
            blocks=[]
            for face in faces:
                cells=[rows[face]]
                for col,level in ((0,0.),(0,1.),(1,0.),(1,1.),(2,0.)):
                    cells=[q for cell in cells for q in split(cell,col,level)]
                for cell in cells:
                    if len(cell)<3:
                        continue
                    fields=np.split(cell[:,3:].copy(),cuts,axis=1)
                    fraction=np.clip(cell[:,:2].min(1),0,1)
                    fields[pi]-=(END_SETBACK/1000*fraction)[:,None]*inverse[:,0]
                    ux,vy=cell[:,:2].mean(0)
                    if 0<min(ux,vy)<1:
                        gx,gy=(1/24.,0.) if ux<vy else (0.,1/2.25)
                        n=fields[ni]@inverse
                        n[:,0]/=1-END_SETBACK*gx
                        n[:,1]+=END_SETBACK*gy*n[:,0]
                        n=n@basis
                        fields[ni][:]=n/np.linalg.norm(n,axis=1)[:,None]
                    indices=np.column_stack((np.zeros(len(cell)-2,int),np.arange(1,len(cell)-1),np.arange(2,len(cell))))
                    blocks.append(np.column_stack(fields)[indices].reshape(-1,cell.shape[1]-3))
            rows,idx=np.unique(np.concatenate(blocks).astype('<f4'),axis=0,return_inverse=True)
            fields=np.split(rows,cuts,axis=1)
            idx=idx.reshape(-1,3)
            tri=fields[pi][idx].astype(float)*1000
            good=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)>2e-10
            used,idx=np.unique(idx[good],return_inverse=True)
            for key,arr in zip(keys,fields):
                attr[key]=stream(doc,binary,attr[key],arr[used])
            primitive['indices']=stream(doc,binary,primitive['indices'],idx.reshape(-1,1),indices=True)
    return doc,binary


def register_work_surface(doc, data):
    """Bring the pad and threaded opening to the existing official area height."""
    from shaker_glb import Replacements, locate
    world=worlds(doc)
    target=world[locate(doc,'LABWARE_PLACEMENT_ORIGIN_ANCHOR')][1,3]*1000
    edits=Replacements(doc,data)
    pad=locate(doc,'THERMAL_INTERFACE_PAD_MESH')
    high=max(((values(doc,data,p['attributes']['POSITION'])@world[pad][:3,:3].T)[:,1]+world[pad][1,3]).max()*1000
             for p in doc['meshes'][doc['nodes'][pad]['mesh']]['primitives'])
    for name in ('THERMAL_INTERFACE_PAD_MESH','ADAPTER_THREAD_RECESS_MESH'):
        idx=locate(doc,name)
        basis=world[idx][:3,:3]
        for prim in doc['meshes'][doc['nodes'][idx]['mesh']]['primitives']:
            a=prim['attributes']
            p=values(doc,data,a['POSITION']).astype(float)
            y=((p@basis.T)[:,1]+world[idx][1,3])*1000
            # Preserve bottom seating and the upper edge profile.
            fraction=np.clip((y-17.05)/(18.60-17.05),0,1)
            p+=np.outer(fraction*(target-high)/1000,np.linalg.inv(basis)[:,1])
            edits.replace(a,'POSITION',p)
            n=values(doc,data,a['NORMAL']).astype(float)@np.linalg.inv(basis)
            n[:,1]/=1+(target-high)/1.55*((y>17.05)&(y<18.60))
            n=n@basis
            edits.replace(a,'NORMAL',n/np.linalg.norm(n,axis=1)[:,None])
    return doc,edits.data
