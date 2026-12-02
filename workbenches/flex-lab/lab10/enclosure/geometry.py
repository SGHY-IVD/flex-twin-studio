"""Geometry in metres. Keep new hardware grouped by its physical surface finish."""
from collections import defaultdict
import math

import numpy as np


def append_view(doc, data, payload, target=None):
    data.extend(bytes(-len(data) % 4))
    view = {'buffer': 0, 'byteOffset': len(data), 'byteLength': len(payload)}
    if target:
        view['target'] = target
    doc['bufferViews'].append(view)
    data.extend(payload)
    return len(doc['bufferViews']) - 1


def accessor(doc, data, values, indices=False):
    values = np.asarray(values, dtype='<u2' if indices else '<f4')
    width = 1 if values.ndim == 1 else values.shape[1]
    item = {'bufferView': append_view(doc, data, values.tobytes(), 34963 if indices else 34962),
            'componentType': 5123 if indices else 5126, 'count': len(values),
            'type': 'SCALAR' if width == 1 else f'VEC{width}',
            'min': values.reshape(-1, width).min(axis=0).tolist(),
            'max': values.reshape(-1, width).max(axis=0).tolist()}
    doc['accessors'].append(item)
    return len(doc['accessors']) - 1


def read(doc, data, index):
    a = doc['accessors'][index]
    v = doc['bufferViews'][a['bufferView']]
    dtype = np.dtype({5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']])
    width = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
    return np.ndarray((a['count'], width), dtype=dtype, buffer=data,
                      offset=v.get('byteOffset', 0) + a.get('byteOffset', 0),
                      strides=(v.get('byteStride', dtype.itemsize * width),dtype.itemsize)).copy()


def triangulate(points):
    for i in range(1, len(points)-1):
        yield [points[0],points[i],points[i+1]]


def split(poly, axis, boundary, direction):
    inside, outside = [], []
    for i, a in enumerate(poly):
        b = poly[(i+1) % len(poly)]
        da, db = (a[axis]-boundary)*direction, (b[axis]-boundary)*direction
        (inside if da >= 0 else outside).append(a)
        if (da < 0 < db) or (db < 0 < da):
            cross = a + (b-a)*(da/(da-db))
            inside.append(cross)
            outside.append(cross)
        elif da == 0:
            outside.append(a)
    return inside, outside



def tangent_space(vertices, normals, uv):
    """Match the selected normal-map UVs on the re-triangulated CAD fragments."""
    pos=np.asarray(vertices).reshape(-1,3,3)
    tex=np.asarray(uv).reshape(-1,3,2)
    n=np.asarray(normals).reshape(-1,3,3)
    e1,e2=pos[:,1]-pos[:,0],pos[:,2]-pos[:,0]
    a,b=tex[:,1]-tex[:,0],tex[:,2]-tex[:,0]
    det=a[:,0]*b[:,1]-a[:,1]*b[:,0]
    safe=np.where(abs(det)>1e-12,det,1.0)[:,None]
    du=((e1*b[:,1,None]-e2*a[:,1,None])/safe)[:,None,:]
    dv=((e2*a[:,0,None]-e1*b[:,0,None])/safe)[:,None,:]
    t=du-n*(n*du).sum(axis=-1,keepdims=True)
    leng=np.linalg.norm(t,axis=-1,keepdims=True)
    fallback=np.zeros_like(n)
    np.put_along_axis(fallback,abs(n).argmin(axis=-1,keepdims=True),1.0,axis=-1)
    t=np.where(leng>1e-12,t,np.cross(fallback,n))
    t/=np.linalg.norm(t,axis=-1,keepdims=True)
    w=np.where((np.cross(n,t)*dv).sum(axis=-1,keepdims=True)<0,-1,1)
    return np.concatenate((t,w),axis=-1).reshape(-1,4)


def punch(doc, data, mesh, boxes, rear_z):
    """Cut only the outer two CAD sheets. Interpolate every original UV set."""
    for source in (mesh['primitives'][0],mesh['primitives'][2]):
        attrs = source['attributes']
        if list(attrs)[0] != 'POSITION':
            raise ValueError('Unexpected Flex vertex attribute order')
        columns = {key: read(doc,data,i) for key,i in attrs.items()}
        full = np.column_stack(list(columns.values()))
        ids = read(doc,data,source['indices']).reshape(-1,3)
        tri = columns['POSITION'][ids]
        original = np.ones(len(ids), dtype=bool)
        fragments = []
        # Both portals are rectangles in the same body-local rear plane.
        # A single original CAD face may bridge both sockets.
        for fi in np.flatnonzero(tri[:,:,2].min(axis=1) < rear_z+.022):
            t = tri[fi]
            pending = [full[ids[fi]].astype(float)]
            touched = False
            for xmin,xmax,ymin,ymax in boxes:
                if t[:,0].max() <= xmin or t[:,0].min() >= xmax or t[:,1].max() <= ymin or t[:,1].min() >= ymax:
                    continue
                remaining = []
                for polygon in pending:
                    inner = list(polygon)
                    outer = []
                    for axis,wall,sign in ((0,xmin,1),(0,xmax,-1),(1,ymin,1),(1,ymax,-1),(2,rear_z+.022,-1)):
                        inner, part = split(inner,axis,wall,sign)
                        if len(part) >= 3:
                            outer.append(part)
                        if len(inner) < 3:
                            break
                    if len(inner) >= 3:
                        touched = True
                        remaining.extend(outer)
                    else:
                        remaining.append(polygon)
                pending = remaining
            if touched:
                original[fi] = False
                for poly in pending:
                    for f in triangulate(poly):
                        a,b,c = [v[:3] for v in f]
                        if np.linalg.norm(np.cross(b-a,c-a)) > 1e-11:
                            fragments.extend(f)
        if not fragments or original.all():
            raise ValueError('Flex rear CAD sheet did not intersect both service openings')
        source['indices'] = accessor(doc,data,ids[original].ravel(),True)
        vertices = np.array(fragments)
        new = {}
        start = 0
        for key, array in columns.items():
            width = array.shape[1]
            vals = vertices[:,start:start+width]
            if key == 'NORMAL':
                vals = vals/np.linalg.norm(vals,axis=1)[:,None]
            new[key] = accessor(doc,data,vals)
            start += width
        material = doc['materials'][source['material']]
        if material.get('normalTexture'):
            uv = f"TEXCOORD_{material['normalTexture'].get('texCoord',0)}"
            normal=read(doc,data,new['NORMAL'])
            tangent=tangent_space(vertices[:,:3],normal,read(doc,data,new[uv]))
            new['TANGENT']=accessor(doc,data,tangent)
        mesh['primitives'].append({'attributes':new,'material':source['material']})


class Frame:
    def __init__(self, origin, right, up):
        self.origin, self.right, self.up = map(np.array,(origin,right,up))
        self.normal = np.cross(self.right,self.up)

    def point(self,u,v,d=0):
        return self.origin+self.right*u+self.up*v+self.normal*d


def rect(x,y,w,h,r=0):
    if r == 0:
        return [(x-w/2,y-h/2),(x+w/2,y-h/2),(x+w/2,y+h/2),(x-w/2,y+h/2)]
    points = []
    for a,b,phase in ((1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)):
        for step in (0,45,90):
            angle = math.radians(phase+step)
            points.append((x+a*(w/2-r)+r*math.cos(angle),y+b*(h/2-r)+r*math.sin(angle)))
    return points


def circ(x,y,r,n=24):
    return [(x+r*math.cos(2*math.pi*i/n), y+r*math.sin(2*math.pi*i/n)) for i in range(n)]


def linear(c):
    x = c/255
    return x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4


class Hardware:
    def __init__(self):
        self.faces = defaultdict(list)

    def face(self,finish,points,tint,uv=None):
        color = tuple(linear(c) for c in tint)
        for i in range(1,len(points)-1):
            k = (0,i,i+1)
            a,b,c = (points[j] for j in k)
            norm = np.cross(b-a,c-a)
            mag = np.linalg.norm(norm)
            if mag <= 1e-12:
                continue
            norm = tuple(norm/mag)
            for j in k:
                self.faces[finish].append((tuple(points[j]),norm,color,tuple(uv[j]) if uv else (0,0)))

    def fill(self,frame,finish,polygon,depth,color):
        self.face(finish,[frame.point(u,v,depth) for u,v in polygon],color)

    def join(self,frame,finish,outer,da,inner,db,color):
        if len(inner) != len(outer):
            raise ValueError('Matching perimeter tessellation required')
        for i in range(len(outer)):
            j=(i+1)%len(outer)
            self.face(finish,[frame.point(*outer[i],da), frame.point(*outer[j],da),
                              frame.point(*inner[j],db),frame.point(*inner[i],db)],color)

    def emit(self,doc,data,mesh,materials):
        for finish, triangles in self.faces.items():
            unique = list(dict.fromkeys(triangles))
            index = {v:i for i,v in enumerate(unique)}
            attrs = {'POSITION':accessor(doc,data,[t[0] for t in unique]),
                     'NORMAL':accessor(doc,data,[t[1] for t in unique])}
            if finish=='ink':
                attrs['TEXCOORD_0'] = accessor(doc,data,[t[3] for t in unique])
            else:
                attrs['COLOR_0'] = accessor(doc,data,[t[2] for t in unique])
            mesh['primitives'].append({'attributes':attrs,'material':materials[finish],
                                       'indices':accessor(doc,data,[index[t] for t in triangles],True)})
