"""Inset the carrier posts and form the landing tray's short, scalloped end.

All dimensions are in assembled millimetres. The module datum, locating rails
and the installed button-guide state remain on the previous interfaces.
"""
from __future__ import annotations

import numpy as np

from scipy.optimize import linprog
from scipy import sparse

from shaker_glb import Replacements, locate, values, worlds


POST_X = 138.90
POST_SHIFT = POST_X - 142.80
# The central land backs the full 2.08 mm width of the locating stop.
CENTER_X = 138.65
CENTER_SHIFT = CENTER_X - 140.60961
POST_GROUPS = ('STANDOFF', 'STANDOFF_FOOT', 'FRAME_SCREW', 'FRAME_SOCKET')
MOVERS = {f'CADDY_{feature}_{number:02d}_MESH' for feature in POST_GROUPS for number in (3,4)}


def smooth(t):
    s = np.clip(t, 0., 1.)
    return s*s*(3.-2.*s), np.where((t>0.) & (t<1.),6.*s*(1.-s),0.)


def tray_displacement(x, z):
    """Translate each fitted recess as a rigid circle and ease the stock inboard."""
    # The post seats' outer profiles lie inside 4 mm radius. In between the
    # posts the central edge clears the X=140 deck screw and carries the stop.
    dist = np.minimum(abs(z-.8), abs(z+86.8))
    t, dt = smooth((dist-4.45)/3.45)
    sign = np.where(abs(z-.8)<abs(z+86.8),np.sign(z-.8),np.sign(z+86.8))
    delta = POST_SHIFT + (CENTER_SHIFT-POST_SHIFT)*t
    ddelta_dz = (CENTER_SHIFT-POST_SHIFT)*dt/3.45*sign
    w, dw = smooth((x-117.0)/20.5)
    return delta*w, delta*dw/20.5, ddelta_dz*w


def fit_cap_interior(mm, faces, dx, origin_x):
    # Older tray caps contain long, nearly collinear triangles. Moving the
    # perimeter can invert their winding even when the machined profile is
    # smooth. Slide interior coplanar vertices, keeping the rim and bores fixed.
    _, representatives, groups = np.unique(np.round(mm,4), axis=0, return_index=True, return_inverse=True)
    groups = groups.reshape(-1)
    grouped = groups[faces]
    corners = mm[faces]
    planar = np.ptp(corners[:,:,1], axis=1) < .00002
    vfixed = np.unique(grouped[~planar])
    movable = (mm[representatives,0] > 110.)
    movable[vfixed] = False
    r = mm[representatives]
    for z0 in (.8,-86.8):
        movable[(r[:,0]-142.8)**2+(r[:,2]-z0)**2 < 4.1**2] = False
    rows = np.flatnonzero(planar)
    t = corners[rows]
    z = t[:,:,2]
    coef = np.stack((z[:,1]-z[:,2], z[:,2]-z[:,0], z[:,0]-z[:,1]), axis=1)
    original = np.sum(coef*(t[:,:,0]-t[:,0:1,0]), axis=1)
    nondeg = np.abs(original)>2e-7
    rows, t, coef, original = rows[nondeg],t[nondeg],coef[nondeg],original[nondeg]
    oriented = coef*np.sign(original)[:,None]
    x = t[:,:,0]+dx[faces[rows]]
    margin = np.minimum(.01,np.abs(original)*.04)
    clearance = np.sum(oriented*(x-x[:,0:1]),axis=1) - margin
    if clearance.min(initial=0.) >= -1e-8:
        return dx
    unknown = np.flatnonzero(movable)
    mapping = np.full(len(representatives),-1, dtype=int)
    mapping[unknown] = np.arange(len(unknown))
    cols = mapping[grouped[rows]].ravel()
    active = cols >= 0
    matrix = sparse.coo_matrix((oriented.ravel()[active],
                               (np.repeat(np.arange(len(rows)),3)[active], cols[active])),
                               shape=(len(rows),len(unknown))).tocsr()
    aub=sparse.hstack((-matrix,matrix))
    adjusted=dx.copy()
    # Evaluate the actual float32 accessor after each solve, because a few CAD
    # slivers are as thin as its precision. Only such faces need extra margin.
    for _ in range(6):
        result=linprog(np.ones(2*len(unknown)),A_ub=aub,b_ub=clearance+1e-9,
                       bounds=(0.,4.),method='highs')
        if not result.success:
            raise ValueError(f'Unable to preserve the tray cap triangle orientation (iteration {_}, {result.message})')
        adjust=np.zeros(len(representatives))
        adjust[unknown]=result.x[:len(unknown)] - result.x[len(unknown):]
        adjusted=dx+adjust[groups]
        encoded=((mm[:,0]+adjusted-origin_x)/1000.).astype('<f4').astype(float)*1000.
        ex=encoded[faces[rows]]
        after=np.sum(oriented*(ex-ex[:,0:1]),axis=1)
        bad=after<np.minimum(np.abs(original)*.002,2e-7)
        if not bad.any():
            return adjusted
        clearance[bad] -= np.maximum(1.2e-6,np.ptp(t[bad,:,2],axis=1)*8e-6)
    raise ValueError('Some tray cap triangles cannot be safely rounded to float32')


def projected_paint(uv, positions, dx, local):
    # The physical paint chart uses the point's two projection axes, 16 mm per
    # repeat. Legacy UV0 also carries charts unrelated to the silver finish.
    choices = np.column_stack((positions,-positions))/16.
    delta = np.abs(uv[:,:,None] - choices[:,None,:])
    which = delta.argmin(axis=2)
    fit = np.take_along_axis(delta,which[:,:,None],axis=2)[:,:,0]
    sign = (which==0).astype(float) - (which==3).astype(float)
    if not local:
        sign *= fit < .015
    return uv + dx[:,None]*sign/16.


def post_neck(doc, data, index, frame):
    from widen_indicator import bisect, replace_stream
    node = doc['nodes'][index]
    primitive, = doc['meshes'][node['mesh']]['primitives']
    att = primitive['attributes']
    if set(att)!= {'POSITION','NORMAL','TEXCOORD_0'}:
        raise ValueError('Unexpected post material layout')
    origin=frame[:3,3]*1000.
    pos=values(doc,data,att['POSITION']).astype(float)*1000.
    pos[:,1]+=origin[1]
    n=values(doc,data,att['NORMAL']);uv=values(doc,data,att['TEXCOORD_0'])
    raw=np.column_stack((pos,n,uv))
    faces=values(doc,data,primitive['indices']).reshape(-1,3)
    band=np.array([-11.30,-10.90,-10.00,-9.75])
    radii=np.array([2.65,2.61,2.25,2.15])
    groups = [raw[faces[np.max(pos[faces,1],axis=1)<band[0]]].reshape(-1,8)]
    for triangle in raw[faces[np.max(pos[faces,1],axis=1)>=band[0]]]:
        pieces=[triangle]
        for level in band:
            pieces = [part for p in pieces for part in bisect(p,1,level)]
        for p in pieces:
            for j in range(1,len(p)-1):
                groups.append(p[[0,j,j+1]])
    v=np.concatenate(groups)
    y=v[:,1].copy()
    f=np.interp(y,band,radii)/2.65
    # Smooth shading spans the two tiny edge breaks in the concentric taper.
    slope=np.gradient(radii,band)/2.65
    slope=np.interp(y,band,slope)
    slope[(y<=band[0]+1.e-6)|(y>=band[-1]-1.e-6)]=0
    # The source top rim has a 0.26 mm edge roll. Translate that whole rim to
    # the new bearing face, preserving its height and retaining the end cap.
    top=np.clip((y+9.75)/6.0,0.,1.)
    dy=-2.8*top
    gy=np.where((y>-9.75)&(y<-3.75),1.-2.8/6.0,1.)
    vx, vz=v[:,0].copy(),v[:,2].copy()
    v[:,0]*=f;v[:,2]*=f
    v[:,1]+=dy
    radial_old=v[:,3].copy()*vx+v[:,5].copy()*vz
    affected=y>band[0]-1e-5
    v[affected,3]/=f[affected];v[affected,5]/=f[affected]
    v[affected,4]=(v[affected,4]-slope[affected]*radial_old[affected]/f[affected])/gy[affected]
    v[affected,3:6]/=np.linalg.norm(v[affected,3:6],axis=1,keepdims=True)
    v[:,1]-=origin[1];v[:,:3]/=1000.
    rows,reverse=np.unique(v.astype('<f4'),axis=0,return_inverse=True)
    for key,chunk in [('POSITION',rows[:,:3]),('NORMAL',rows[:,3:6]),('TEXCOORD_0',rows[:,6:8])]:
        att[key]=replace_stream(doc,data,att[key],chunk,'<f4')
    primitive['indices']=replace_stream(doc,data,primitive['indices'],reverse.reshape(-1,1),'<u4')


def apply(doc, data):
    mats = worlds(doc)
    node_id = locate(doc, 'CADDY_LOWER_TRAY_MESH')
    node = doc['nodes'][node_id]
    frame = mats[node_id]
    if not np.allclose(frame[:3,:3], np.eye(3), atol=1e-9):
        raise ValueError('Unexpected tray frame')
    mesh = doc['meshes'][node['mesh']]
    prim, = mesh['primitives']
    attr = prim['attributes']
    p = values(doc, data, attr['POSITION']).astype(float)
    n = values(doc, data, attr['NORMAL']).astype(float)
    mm = p*1000. + frame[:3,3]*1000.
    dx, dxdx, dxdz = tray_displacement(mm[:,0],mm[:,2])
    faces = values(doc,data,prim['indices']).reshape(-1,3)
    dx = fit_cap_interior(mm, faces, dx, frame[0,3]*1000.)
    if not np.all(1+dxdx>.7):
        raise ValueError('Tray section collapsed')
    position = p.copy()
    position[:,0] += dx/1000.
    normal = n.copy()
    active = (dxdx!=0.) | (dxdz!=0.)
    normal[active,0] = n[active,0]/(1+dxdx[active])
    normal[active,2] = n[active,2]-normal[active,0]*dxdz[active]
    normal[active] /= np.linalg.norm(normal[active],axis=1,keepdims=True)
    edits = Replacements(doc,data)
    edits.replace(attr,'POSITION',position)
    edits.replace(attr,'NORMAL',normal)
    for channel in ('TEXCOORD_0','TEXCOORD_1'):
        uv = values(doc,data,attr[channel])
        local = channel=='TEXCOORD_1'
        edits.replace(attr,channel,projected_paint(uv,p*1000. if local else mm,dx,local))
    # Shorten the handle-side posts at the upper shoulder; the feet and
    # their axes remain fixed. The four tops meet the common -6.0 mm datum.
    for name in ('CADDY_STANDOFF_01_MESH','CADDY_STANDOFF_02_MESH'):
        i=locate(doc,name)
        for primitive in doc['meshes'][doc['nodes'][i]['mesh']]['primitives']:
            a=primitive['attributes']
            pos=values(doc,edits.data,a['POSITION']).astype(float)
            basis=mats[i][:3,:3]
            y=((pos@basis.T)[:,1]+mats[i][1,3])*1000.
            frac=np.clip((y+40.)/35.,0.,1.)
            pos-=np.outer(2.8*frac/1000.,np.linalg.inv(basis)[:,1])
            edits.replace(a,'POSITION',pos)
    for name in sorted(MOVERS):
        i = locate(doc,name)
        item = doc['nodes'][i]
        if not np.isclose(mats[i][0,3]*1000.,142.80,atol=.001):
            raise ValueError(f'Unexpected axis for {name}')
        item['translation'][0] += POST_SHIFT/1000.
        if name in ('CADDY_STANDOFF_03_MESH','CADDY_STANDOFF_04_MESH'):
            post_neck(doc,edits.data,i,mats[i])
    doc['asset'].setdefault('extras', {})['fdtCaddyShortTrayPhoto'] = 1
    return doc, edits.data
