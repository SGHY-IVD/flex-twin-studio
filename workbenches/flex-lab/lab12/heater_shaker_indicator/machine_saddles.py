"""Blender exact-solid milling of the two small deck interface regions (mm)."""
from math import cos, sin, pi, radians
from pathlib import Path
import sys

import bpy
import bmesh
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'caddies'))
from deck_mount import BORE_RADIUS, SADDLE_RADIUS, SHELF_DEPTH, MOUTH_FILLET

HALF_SPAN = 10.


def solid(name, verts, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def loft(name, rings):
    width = len(rings[0])
    faces = [tuple(range(width)), tuple(range(width*(len(rings)-1),width*len(rings)))]
    for k in range(len(rings)-1):
        for i in range(width):
            j=(i+1)%width
            faces.append((k*width+i,k*width+j,(k+1)*width+j,(k+1)*width+i))
    return solid(name, [p for ring in rings for p in ring], faces)


def subtract(stock, cutter):
    modifier = stock.modifiers.new('Machine '+cutter.name, 'BOOLEAN')
    modifier.operation='DIFFERENCE'
    modifier.solver='EXACT'
    modifier.object=cutter
    bpy.context.view_layer.objects.active=stock
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.data.objects.remove(cutter,do_unlink=True)


def vertical_tool(name, profile, low, high):
    return loft(name, [[(x,y,z) for x,z in profile] for y in (low,high)])


def arc(x,z,r,a,b,n):
    return [(x+r*cos(t),z+r*sin(t)) for t in np.linspace(radians(a),radians(b),n+1)]


def section(inner, outer, positive):
    if not positive:
        return [(inner,0),(outer,0),(outer,-6),(inner,-6)]
    # Match the top and bottom chamfer stations of the retained +X casting.
    stations=[(.13,0),(.065,-.015),(.018,-.055),(0,-.13),
              (0,-5.88),(.02,-5.95),(.067,-5.982),(.12,-6)]
    return [(outer-d,y) for d,y in stations]+[(inner+d,y) for d,y in stations[::-1]]


def machine(positive):
    outer=6 if positive else 4
    rings=[]
    # Constant inside edge on the short crossbar, including behind the U.
    for z in (-HALF_SPAN, HALF_SPAN):
        rings.append([(x,y,z) for x,y in section(-6 if positive else -8,outer,positive)])
    stock=loft('Stock',rings)
    r,fillet=SADDLE_RADIUS,MOUTH_FILLET
    u=arc(outer-fillet,-r-fillet,fillet,0,90,10)
    u+=arc(0,0,r,-90,-270,80)
    u+=arc(outer-fillet,r+fillet,fillet,-90,0,10)
    u += [(outer+2,r+fillet),(outer+2,-r-fillet)]
    pocket=vertical_tool('Open U seat',u,-SHELF_DEPTH,1)
    subtract(stock,pocket)
    subtract(stock,vertical_tool('Through hole',arc(0,0,BORE_RADIUS,0,360,96)[:-1],-7,1))
    mesh=stock.data
    for poly in mesh.polygons:
        poly.use_smooth=True
    mesh.set_sharp_from_angle(angle=radians(36))
    mesh.update()
    mesh.calc_loop_triangles()
    normals=mesh.corner_normals
    triangles=[]
    for tri in mesh.loop_triangles:
        pts=np.array([mesh.vertices[v].co[:] for v in tri.vertices])
        # Open sections splice into the retained parent mesh.
        if any(np.max(abs(pts[:,2]-k))<1e-5 for k in (-HALF_SPAN,HALF_SPAN)):
            continue
        if not positive and np.max(abs(pts[:,0]+8))<1e-5:
            continue
        triangles.append(np.column_stack((pts,[normals[i].vector[:] for i in tri.loops])))
    return np.asarray(triangles)


if __name__=='__main__':
    np.savez(sys.argv[-1],negative=machine(False),positive=machine(True))
