"""GEOS planar difference and constrained triangulation of pocketed plate surfaces."""
import ctypes as C
import ctypes.util
import json
import numpy as np

lib=C.CDLL(ctypes.util.find_library('geos_c'))
ptr=C.c_void_p
def bind(name,result,*args):
    f=getattr(lib,name);f.restype=result;f.argtypes=args
    return f

bind('initGEOS',None,ptr,ptr)(None,None)
read_wkt=bind('GEOSGeomFromWKT',ptr,C.c_char_p)
union=bind('GEOSUnaryUnionPrec',ptr,ptr,C.c_double)
difference=bind('GEOSDifferencePrec',ptr,ptr,ptr,C.c_double)
cdt=bind('GEOSConstrainedDelaunayTriangulation',ptr,ptr)
destroy=bind('GEOSGeom_destroy',None,ptr)
free=bind('GEOSFree',None,ptr)
writer=bind('GEOSGeoJSONWriter_create',ptr)()
as_json=bind('GEOSGeoJSONWriter_writeGeometry',ptr,ptr,ptr,C.c_int)

def merged(polygons):
    rings=[]
    for p in polygons:
        points=','.join(f'{x:.5f} {z:.5f}' for x,z in [*p,p[0]])
        rings.append(f'(({points}))')
    source=read_wkt(('MULTIPOLYGON ('+','.join(rings)+')').encode())
    result=union(source,.0001)
    destroy(source)
    if not result:raise ValueError('Invalid plate outline')
    return result

def plane(outlines, holes):
    g=merged(outlines)
    if len(holes):
        void=merged(holes);new=difference(g,void,.0001);destroy(g);destroy(void);g=new
    mesh=cdt(g)
    if not mesh:raise ValueError('Invalid plate triangulation')
    raw=as_json(writer,mesh,0)
    obj=json.loads(C.string_at(raw))
    free(raw);destroy(mesh);destroy(g)
    return np.asarray([p['coordinates'][0][:3] for p in obj['geometries']])

def rounded(points,r):
    points=np.asarray(points,float)
    loop=[]
    for a,b,c in zip(np.roll(points,1,axis=0),points,np.roll(points,-1,axis=0)):
        left,right=a-b,c-b
        d=min(r,.47*np.linalg.norm(left),.47*np.linalg.norm(right))
        start=b+left*d/np.linalg.norm(left);end=b+right*d/np.linalg.norm(right)
        for t in np.linspace(0,1,9):
            loop.append((1-t)**2*start+2*(1-t)*t*b+t*t*end)
    return np.array(loop)

def rect(x0,x1,z0,z1,r):
    return rounded([(x0,z0),(x1,z0),(x1,z1),(x0,z1)],r)

def circle(x,z,r,n=48):
    a=np.arange(n)*2*np.pi/n
    return np.column_stack([x+r*np.cos(a),z+r*np.sin(a)])
