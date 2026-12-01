"""Round the existing sharp transition between plate top and wall inside the original envelope."""
from collections import defaultdict
import math
import numpy as np

# Source centers/pitch in metres, matching WELL_*_TOP_ANCHOR, with a visually fitted tooling radius.
TYPES = {
    "nest_96_wellplate_200ul_flat": ((.0143,-.0742),.009,12,8,False,.00022),
    "corning_384_wellplate_112ul_flat": ((.01212,-.07648),.0045,24,16,True,.000135),
}


def pos_values(doc, buf, prim):
    a=doc["accessors"][prim["attributes"]["POSITION"]]
    v=doc["bufferViews"][a["bufferView"]]
    return np.ndarray((a["count"],3),dtype="<f4",buffer=buf,offset=v.get("byteOffset",0)+a.get("byteOffset",0),
                      strides=(v.get("byteStride",12),4)).copy()


def append(doc, buf, array, is_index=False):
    array=np.asarray(array,dtype="<u2" if is_index else "<f4")
    dims=1 if is_index else array.shape[1]
    buf.extend(bytes(-len(buf)%4))
    view={"buffer":0,"byteOffset":len(buf),"byteLength":array.nbytes,"target":34963 if is_index else 34962}
    buf.extend(array.tobytes())
    doc["bufferViews"].append(view)
    a={"bufferView":len(doc["bufferViews"])-1,"count":len(array),"componentType":5123 if is_index else 5126,
       "type":"SCALAR" if is_index else "VEC"+str(dims)}
    a["min"]=array.reshape(-1,dims).min(axis=0).tolist()
    a["max"]=array.reshape(-1,dims).max(axis=0).tolist()
    doc["accessors"].append(a)
    return len(doc["accessors"])-1


def bevel(doc,buf,model,top,inside):
    origin,pitch,cols,rows,square,radius=TYPES[model]
    top_prim,inner_prim=top["primitives"][0],inside["primitives"][0]
    wall=pos_values(doc,buf,inner_prim)
    y=wall[:,1].max()
    upper=np.isclose(wall[:,1],y,atol=1e-7)
    # Weld only the lip's separate normal/UV vertices for measuring its polygon.
    top_points=np.unique(np.round(wall[upper][:,[0,2]],8),axis=0)
    grid=defaultdict(list)
    for xz in top_points:
        col,row=np.rint((xz-origin)/pitch).astype(int)
        if 0<=col<cols and 0<=row<rows: grid[col,row].append(xz)
    if len(grid)!=cols*rows: raise ValueError(f"Incomplete well rims: {model}")
    wall[upper,1]-=radius
    inner_prim["attributes"]["POSITION"]=append(doc,buf,wall)
    expanded={}
    verts,norms,indices=[],[],[]
    for (col,row),points in grid.items():
        ctr=np.array(origin)+np.array([col,row])*pitch
        points=np.array(points)
        delta=points-ctr
        angles=np.arctan2(delta[:,1],delta[:,0])
        delta=delta[np.argsort(angles)]
        if square:
            half=np.abs(delta).max()
            outward=delta/half
            normal=np.where(np.abs(np.abs(delta)-half)<5e-7,np.sign(delta),0)
        else:
            outward=delta/np.linalg.norm(delta,axis=1,keepdims=True)
            normal=outward.copy()
        normal=normal/np.linalg.norm(normal,axis=1,keepdims=True)
        count=len(points);base=len(verts)
        for theta in [0,math.pi/4,math.pi/2]:
            xz=ctr+delta+outward*radius*(1-math.cos(theta))
            yy=y-radius*(1-math.sin(theta))
            verts.extend(np.column_stack((xz[:,0],np.full(count,yy),xz[:,1])))
            norms.extend(np.column_stack((-normal[:,0]*math.cos(theta),np.full(count,math.sin(theta)),-normal[:,1]*math.cos(theta))))
        for old,new in zip(ctr+delta,ctr+delta+outward*radius,strict=True):
            expanded[tuple(np.rint(old*1e7).astype(int))]=new
        for band in (0,1):
            for a in range(count):
                b=(a+1)%count
                lo=base+band*count;hi=lo+count
                indices.extend((hi+a,lo+a,hi+b,hi+b,lo+a,lo+b))
    if len(verts)>65535: raise ValueError("Well bevel exceeds 16-bit indices")
    positions=pos_values(doc,buf,top_prim)
    for p in positions:
        new=expanded.get(tuple(np.rint(p[[0,2]].astype(float)*1e7).astype(int)))
        if new is not None: p[0],p[2]=new
    top_prim["attributes"]["POSITION"]=append(doc,buf,positions)
    doc["materials"].append({"name":"R09_CLEAR_MOLDED_WELL_LIP",
        "pbrMetallicRoughness":{"baseColorFactor":[.92,.94,.94,1],"roughnessFactor":.085,"metallicFactor":0},
        "extensions":{"KHR_materials_transmission":{"transmissionFactor":.55},"KHR_materials_ior":{"ior":1.58},
                      "KHR_materials_volume":{"thicknessFactor":.00021}},
        "extras":{"r09Finish":"molded_well_lip"}})
    top["primitives"].append({"attributes":{"POSITION":append(doc,buf,verts),"NORMAL":append(doc,buf,norms)},
                              "indices":append(doc,buf,indices,True),"material":len(doc["materials"])-1})


def profile_skirt(doc, buf, mesh):
    """Fit a moulded lower foot and a shallow upper shoulder inside the original bounds."""
    prim = mesh["primitives"][0]
    xyz = pos_values(doc, buf, prim)
    minimum, maximum = xyz.min(axis=0), xyz.max(axis=0)
    xa, ya, za = minimum
    xb, yb, zb = maximum
    a = doc["accessors"][prim["indices"]]
    v = doc["bufferViews"][a["bufferView"]]
    dtype = {5123:"<u2", 5125:"<u4"}[a["componentType"]]
    tris = np.frombuffer(buf, dtype, a["count"], v.get("byteOffset",0)+a.get("byteOffset",0)).copy().reshape(-1,3)
    coords = xyz[tris]
    outer = np.zeros(len(tris),dtype=bool)
    for axis, edge in ((0,xa),(0,xb),(2,za),(2,zb)):
        outer |= np.all(np.abs(coords[:,:,axis]-edge)<1e-7,axis=1)
    if np.count_nonzero(outer) != 8:
        raise ValueError("Unexpected plate skirt topology: expected four rectangular outer walls")
    # Start and end on the unmodified endcap outlines. The previous rectangular wall
    # is replaced to avoid z fighting. Wall thickness in R08 is 0.65 mm.
    prim["indices"] = append(doc,buf,tris[~outer].astype("<u2").ravel(),True)
    profile = ((ya,0.), (.00032,0.), (.00172,0.), (.00212,.00026), (.00280,.00035),
               (yb-.00127,.00035), (yb-.00052,.00018), (yb,0.))
    corners = []
    for y,d in profile:
        corners.append([(xa+d,y,zb-d),(xb-d,y,zb-d),(xb-d,y,za+d),(xa+d,y,za+d)])
    verts, normals, faces = [], [], []
    for lower,upper in zip(corners,corners[1:]):
        for i in range(4):
            j = (i+1)%4
            q = np.array((lower[i],lower[j],upper[j],upper[i]))
            n = np.cross(q[1]-q[0],q[2]-q[0]);n /= np.linalg.norm(n)
            k = len(verts)
            faces.extend((k,k+1,k+2,k,k+2,k+3));verts.extend(q);normals.extend([n]*4)
    mesh["primitives"].append({
        "attributes":{"POSITION":append(doc,buf,verts), "NORMAL":append(doc,buf,normals)},
        "indices":append(doc,buf,faces,True),"material":prim["material"],
        "extras":{"detail":"moulded foot and upper shoulder; profile visually estimated"}})


# Single-stroke outlines for the clear moulded index marks at the rim.
# A blank separates strokes. Coordinates index a 3x5 grid from the upper left.
GLYPHS = {
    'A': ('c315e','68'), 'B': ('c015767bdc',), 'C': ('2139de',),
    'D': ('c015bdc',), 'E': ('20ce','67'), 'F': ('c02','67'),
    'G': ('2139de87',), 'H': ('0c','2e','68'), 'I': ('02','1d','ce'),
    'J': ('2bd9',), 'K': ('0c','26e'), 'L': ('0ce',), 'M': ('c072e',),
    'N': ('c0e2',), 'O': ('15bd931',), 'P': ('c01576',),
    '0': ('15bd931',), '1': ('31d','ce'), '2': ('3158ce',),
    '3': ('01576','7bdc',), '4': ('268','2e'), '5': ('2067bdc',),
    '6': ('2139de876',), '7': ('02d',), '8': ('1357bd971',),
    '9': ('13752e',),
}


def emboss_indices(doc, buf, model, top):
    """Stamp the top rows and columns in the same clear resin as the well lip."""
    (x0,z0), pitch, cols, rows, square, _ = TYPES[model]
    top_y = float(pos_values(doc,buf,top["primitives"][0])[:,1].max())
    height = .00155 if square else .00235
    width, radius, relief = height*.52, height*.058, .000065
    verts, normals, faces = [], [], []

    def glyph(char, cx, cz):
        for stroke in GLYPHS[char]:
            coords = [int(v,16) for v in stroke]
            for a,b in zip(coords,coords[1:]):
                def point(i):
                    return np.array([cx+(i%3-1)*width/2,cz+(i//3-2)*height/4])
                p,q = point(a),point(b)
                delta = q-p
                if not delta.any():
                    continue
                # A shallow roof makes an actual highlight on either side of a stroke.
                across = np.array([-delta[1],delta[0]])/np.linalg.norm(delta)
                cross = [(-radius,0.),(0.,relief),(radius,0.)]
                for (u,y), (v,h) in zip(cross,cross[1:]):
                    strip = [[pt[0],top_y+dy+.000003,pt[1]] for pt,dy in (
                        (p+across*u,y),(p+across*v,h),(q+across*v,h),(q+across*u,y))]
                    n = np.cross(np.subtract(strip[1],strip[0]),np.subtract(strip[2],strip[0]))
                    n /= np.linalg.norm(n)
                    idx=len(verts);verts.extend(strip);normals.extend([n]*4)
                    faces.extend((idx,idx+1,idx+2,idx,idx+2,idx+3))

    for r in range(rows):
        glyph(chr(ord('A')+r),x0-(.0043 if square else .0058),z0+r*pitch)
    for c in range(cols):
        label=str(c+1)
        for j,char in enumerate(label):
            glyph(char,x0+c*pitch+(j-(len(label)-1)/2)*width*1.45,
                  z0-(.00355 if square else .00545))
    top["primitives"].append({"attributes":{"POSITION":append(doc,buf,verts),"NORMAL":append(doc,buf,normals)},
                              "indices":append(doc,buf,faces,True),"material":top["primitives"][1]["material"]})
