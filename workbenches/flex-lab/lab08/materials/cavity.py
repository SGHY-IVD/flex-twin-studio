"""Store cosine-weighted, per-vertex local visibility in an independent glTF AO UV.

The one-dimensional linear ramp converts interpolated geometric visibility into
the standard occlusionTexture R channel. This retains vertex/index counts and
the separate R07 tip finish UV. Blender or Three.js can interpolate the same field.
"""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent


def target(mesh, material):
    key = material.get("extras", {}).get("material_key")
    if key == "tip_pp" and mesh.get("name", "").startswith("Hollow_tip_"):
        return "tip"
    if key == "well_pp" and mesh.get("name", "").startswith("WELL_INTERIORS_MESH"):
        return "well"


def array(doc, binary, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    dt = np.dtype({5121:"u1", 5123:"<u2", 5125:"<u4",5126:"<f4"}[a["componentType"]])
    n = {"SCALAR":1, "VEC2":2,"VEC3":3}[a["type"]]
    return np.ndarray((a["count"], n), dtype=dt, buffer=binary,
        offset=v.get("byteOffset", 0)+a.get("byteOffset", 0),
        strides=(v.get("byteStride", dt.itemsize*n), dt.itemsize))


def geometry(doc,b,pr):
    pos=array(doc,b,pr["attributes"]["POSITION"])
    norm=array(doc,b,pr["attributes"]["NORMAL"])
    faces=array(doc,b,pr["indices"]).reshape(-1,3)
    dg=sha256()
    for arr in (pos,norm,faces.astype("<u4")):
        dg.update(np.ascontiguousarray(arr).tobytes())
    return dg.hexdigest()[:24],pos,norm,faces


@lru_cache(maxsize=1)
def baked():
    with np.load(HERE/"cavity_visibility.npz") as data:
        return {key:data[key] for key in data.files}


def patch(doc, binary):
    eligible=[]
    other_materials=set()
    for mesh in doc.get("meshes", []):
        for prim in mesh["primitives"]:
            mi=prim.get("material")
            if mi is None:
                continue
            mat=doc["materials"][mi]
            if target(mesh,mat):
                if not mat.get("extras",{}).get("R08CavityAmbientVisibility"):
                    eligible.append((mesh,prim,mi))
            else:
                other_materials.add(mi)
    if not eligible:
        return doc,binary
    out=bytearray(binary[:doc["buffers"][0]["byteLength"]])
    def view(blob, target_kind=None):
        out.extend(bytes(-len(out)%4))
        views=doc["bufferViews"]
        item={"buffer":0,"byteOffset":len(out),"byteLength":len(blob)}
        if target_kind:
            item["target"]=target_kind
        views.append(item);out.extend(blob)
        return len(views)-1
    ramp=np.arange(256,dtype=np.uint8).reshape(1,256)
    stream=BytesIO();Image.fromarray(ramp).save(stream,format="PNG")
    images=doc.setdefault("images",[]); textures=doc.setdefault("textures",[])
    images.append({"name":"R08_Cavity_AO_linear","mimeType":"image/png","bufferView":view(stream.getvalue())})
    samplers=doc.setdefault("samplers",[]);samp={"magFilter":9729,"minFilter":9729,"wrapS":33071,"wrapT":33071}
    if samp not in samplers:
        samplers.append(samp)
    tex=len(textures)
    textures.append({"name":"R08_Cavity_AO_linear","source":len(images)-1,"sampler":samplers.index(samp)})
    coords={}; clones={}
    for mesh,prim,mi in eligible:
        dg,pos,norm,faces=geometry(doc,binary,prim)
        if dg not in coords:
            vis=baked()[dg]
            assert len(vis)==len(pos)
            uv=np.empty((len(vis),2),dtype="<u2")
            uv[:,0]=np.rint((vis.astype(float)+.5)*65535/256).astype("<u2")
            uv[:,1]=32768
            a={"bufferView":view(uv.tobytes(),34962),"componentType":5123,"normalized":True,"type":"VEC2","count":len(pos)}
            coords[dg]=len(doc["accessors"]);doc["accessors"].append(a)
        attrs=prim["attributes"]
        if "TEXCOORD_1" in attrs:
            raise ValueError("R07 cavity mesh already uses UV1: "+mesh["name"])
        attrs["TEXCOORD_1"]=coords[dg]
        if mi in other_materials:
            if mi not in clones:
                clones[mi]=len(doc["materials"])
                doc["materials"].append(deepcopy(doc["materials"][mi]))
            mi=clones[mi];prim["material"]=mi
        mat=doc["materials"][mi]
        strength=.78 if target(mesh,mat)=="tip" else .73
        mat["occlusionTexture"]={"index":tex,"texCoord":1,"strength":strength}
        mat["extras"]["R08CavityAmbientVisibility"]="geometry-baked cosine hemisphere visibility; UV1"
    doc["buffers"][0]["byteLength"]=len(out)
    return doc,bytes(out)
