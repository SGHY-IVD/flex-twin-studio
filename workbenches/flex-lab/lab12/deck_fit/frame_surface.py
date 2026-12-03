"""Cut legacy frame triangles on the boundaries of the installation deformation.

All rows of both UV charts are interpolated on the original triangle. Equal
edge intersections are computed in canonical endpoint order to avoid cracks.
"""
import numpy as np


def split(poly, column, level):
    side = poly[:, column]-level
    if side.min() >= -1.e-9 or side.max() <= 1.e-9:
        return [poly]
    halves = [[], []]
    for i, point in enumerate(poly):
        j = (i+1) % len(poly)
        if side[i] <= 0:
            halves[0].append(point)
        if side[i] >= 0:
            halves[1].append(point)
        if side[i]*side[j] < 0:
            a,b = (point,poly[j]) if side[i]<0 else (poly[j],point)
            t = (level-a[column])/(b[column]-a[column])
            cut = a+(b-a)*t
            cut[column] = level
            for h in halves:
                h.append(cut)
    return [np.array(h) for h in halves if len(h)>=3]


def subdivide(attrs, faces, canonical, height, cuts=None):
    # Keep canonical coordinates in separate columns. Local metre positions
    # and every glTF attribute are carried unchanged until the actual warp.
    keys = list(attrs)
    widths = [attrs[k].shape[1] for k in keys]
    x,z = canonical(attrs['POSITION'])
    rows = np.column_stack([x,z,height,*[attrs[k] for k in keys]])
    if cuts is None:
        cuts = ((0,(-110.12,-101.,-85.,125.,133.,141.5,143.12,144.3)),
            (1,(-58.,-53.,-33.,-28.)), (2,(-5.,)))
    # Z changes are local to positive X. A long triangle spanning both ends is
    # first split in X, so no seam is introduced in the neutral span.
    row_list=list(rows)
    cache={r.tobytes():i for i,r in enumerate(rows)}
    triangles=[]
    for face in faces:
        poly=rows[face]
        pending=[poly]
        for column,limits in cuts:
            lo,hi=poly[:,column].min(),poly[:,column].max()
            for cut in limits:
                if lo<cut<hi:
                    pending=[q for p in pending for q in
                             ([p] if column==1 and p[:,0].max()<=125.+1.e-8 else split(p,column,cut))]
        if len(pending)==1:
            triangles.append(face)
            continue
        for p in pending:
            ids=[]
            for row in p:
                key=row.tobytes()
                if key not in cache:
                    cache[key]=len(row_list)
                    row_list.append(row)
                ids.append(cache[key])
            triangles.extend([ids[0],ids[k],ids[k+1]] for k in range(1,len(ids)-1))
    packed=np.asarray(row_list)[:,3:]
    streams=dict(zip(keys,np.split(packed,np.cumsum(widths)[:-1],axis=1),strict=True))
    return streams,np.array(triangles)


def stream(doc, data, old_id, array, indices=False):
    old=doc['accessors'][old_id]
    ctype=(5123 if array.max()<=65535 else 5125) if indices else 5126
    packed=np.asarray(array,dtype={5123:'<u2',5125:'<u4',5126:'<f4'}[ctype],order='C')
    data.extend(bytes((-len(data))%4))
    view=dict(doc['bufferViews'][old['bufferView']],byteOffset=len(data),byteLength=packed.nbytes)
    view.pop('byteStride',None)
    acc=dict(old,bufferView=len(doc['bufferViews']),count=len(packed),componentType=ctype)
    acc.pop('byteOffset',None)
    for key,fn in [('min',np.min),('max',np.max)]:
        if key in acc:acc[key]=fn(packed,axis=0).tolist()
    doc['bufferViews'].append(view)
    doc['accessors'].append(acc)
    data.extend(packed.tobytes())
    return len(doc['accessors'])-1
