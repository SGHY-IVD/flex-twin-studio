"""Build the shared socket-head fastener and reinstance installed caddy hardware."""
from pathlib import Path
import sys
import numpy as np
from frame_surface import stream
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'caddies'),str(HERE.parent/'heater_shaker_master/Sources')]
from deck_mount import HEAD_TOP,HEAD_RADIUS,BEARING,SHANK_RADIUS,SHANK_END,PILOT_RADIUS,DRIVE_DEPTH
from shaker_glb import read,write,values,compact_binary
SOURCE=HERE.parent/'caddies/Flex_Deck_Socket_Head.glb'
NAMES={'CADDY_DECK_SOCKET_HEADS_R12','CADDY_DECK_SCREW_POSX_OPTIONAL'}

def build():
    doc,buf=read(SOURCE)
    p=doc['meshes'][0]['primitives'][0]
    angle=np.linspace(0,2*np.pi,97)[:-1]
    u=np.column_stack([np.cos(angle),np.sin(angle)])
    # Flat-sided hex for the drive, circular shoulder and lower clearance profile.
    hex_factor=np.cos(np.pi/6)/np.cos(angle%(np.pi/3)-np.pi/6)
    def ring(radius,y,hexagon=False):
        r=radius*hex_factor if hexagon else np.full(len(u),radius)
        return np.column_stack([r*u[:,0],np.full(len(u),y),r*u[:,1]])
    bands=[(ring(1.30,SHANK_END),'flat'),(ring(PILOT_RADIUS,SHANK_END+.25),'round'),
           (ring(PILOT_RADIUS,-9.18),'round'),(ring(SHANK_RADIUS,-8.72),'round'),
           (ring(SHANK_RADIUS,BEARING),'round'),(ring(HEAD_RADIUS-.11,BEARING),'flat'),
           (ring(HEAD_RADIUS,BEARING+.11),'round'),(ring(HEAD_RADIUS,HEAD_TOP-.20),'round'),
           (ring(HEAD_RADIUS-.20,HEAD_TOP),'round'),(ring(1.59,HEAD_TOP,True),'flat'),
           (ring(1.45,HEAD_TOP-.13,True),'hex'),(ring(1.45,HEAD_TOP-DRIVE_DEPTH,True),'hex')]
    triangles=[]
    def face(tri,n):
        triangles.append(np.column_stack((np.asarray(tri)/1000,n)))
    j=np.roll(np.arange(len(u)),-1)
    for (a,_),(b,kind) in zip(bands,bands[1:]):
        norm=np.cross(b-a,b[j]-a);norm/=np.linalg.norm(norm,axis=1,keepdims=True)
        edges=norm+np.roll(norm,1,axis=0);edges/=np.maximum(np.linalg.norm(edges,axis=1,keepdims=True),1e-12)
        for i,k in enumerate(j):
            n0,n1=(edges[i],edges[k]) if kind=='round' else (norm[i],norm[i])
            face([a[i],b[i],b[k]],[n0,n0,n1]);face([a[i],b[k],a[k]],[n0,n1,n1])
    for (r,_),sign in [(bands[0],-1),(bands[-1],1)]:
        for i,k in enumerate(j):
            face([r.mean(0),r[k],r[i]] if sign>0 else [r.mean(0),r[i],r[k]],[[0,sign,0]]*3)
    v,ix=np.unique(np.vstack(triangles).round(9),axis=0,return_inverse=True)
    for key,arr in [('POSITION',v[:,:3]),('NORMAL',v[:,3:])]:
        p['attributes'][key]=stream(doc,buf,p['attributes'][key],arr)
    p['indices']=stream(doc,buf,p['indices'],ix[:,None],indices=True)
    doc['asset'].setdefault('extras',{})['dimensionsMm']=dict(underHeadLength=BEARING-SHANK_END,hexSocketDepth=DRIVE_DEPTH)
    write(SOURCE,*compact_binary(doc,buf))

def sync_caddy(doc,buf):
    nodes=[n for n in doc['nodes'] if n.get('name') in NAMES]
    if not nodes:return doc,buf
    src,sbuf=read(SOURCE);sp=src['meshes'][0]['primitives'][0]
    xyz=values(src,sbuf,sp['attributes']['POSITION'])
    normals=values(src,sbuf,sp['attributes']['NORMAL'])
    idx=values(src,sbuf,sp['indices']).astype(int)
    for n in nodes:
        if 'translation' in n or 'matrix' in n:raise ValueError('Unexpected screw node transform')
        p,=doc['meshes'][n['mesh']]['primitives'];a=p['attributes']
        old=values(doc,buf,a['POSITION'])*1000
        centers=[]
        for positive in (False,True):
            half=old[(old[:,0]>0)==positive]
            if len(half):centers.append([round(float((half[:,0].min()+half[:,0].max())/2),3),0,-43])
        points=np.concatenate([xyz+np.array(c)/1000 for c in centers])
        a['POSITION']=stream(doc,buf,a['POSITION'],points)
        a['NORMAL']=stream(doc,buf,a['NORMAL'],np.tile(normals,(len(centers),1)))
        p['indices']=stream(doc,buf,p['indices'],np.concatenate([idx+i*len(xyz) for i in range(len(centers))]),indices=True)
    return compact_binary(doc,buf)

if __name__=='__main__':build()
