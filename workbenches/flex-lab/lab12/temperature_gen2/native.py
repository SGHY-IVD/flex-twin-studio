"""Recover an editable current mesh scene and verify it against the released LOD0."""
import json
import struct
import sys
from hashlib import sha256
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
TARGET = HERE.parent / "deck_fit/GLB/Flex_Temperature_GEN2_LOD0.glb"
SOURCE = HERE / "Blender/Temperature_GEN2_Registered.blend"
TYPES = {5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}


def verify():
    blob = TARGET.read_bytes()
    size = struct.unpack_from("<I",blob,12)[0]
    doc = json.loads(blob[20:20+size])
    binary = blob[28+size:]
    def stream(i, width):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        dtype = np.dtype(TYPES[a["componentType"]])
        return np.ndarray((a["count"],width),dtype,buffer=binary,
                          offset=view.get("byteOffset",0)+a.get("byteOffset",0),
                          strides=(view.get("byteStride",width*dtype.itemsize),dtype.itemsize))
    basis = Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1)))
    parents = {i:n["name"] for n in doc["nodes"] for i in n.get("children",[])}
    objects = bpy.context.scene.objects
    assert {n["name"] for n in doc["nodes"]} == {o.name for o in objects}
    largest = 0.
    triangles = 0
    for i,n in enumerate(doc["nodes"]):
        obj = objects[n["name"]]
        assert (obj.parent.name if obj.parent else None) == parents.get(i)
        if "matrix" in n:
            transform = Matrix(np.array(n["matrix"]).reshape(4,4).T)
        else:
            x,y,z,w = n.get("rotation",[0,0,0,1])
            transform = Matrix.LocRotScale(Vector(n.get("translation",[0,0,0])),Quaternion((w,x,y,z)),Vector(n.get("scale",[1,1,1])))
        np.testing.assert_allclose(obj.matrix_local,basis@transform@basis.inverted(),rtol=0,atol=3.e-6)
        if "mesh" not in n:
            continue
        target = doc["meshes"][n["mesh"]]
        parts = target["primitives"]
        mesh = obj.data
        mesh.calc_loop_triangles()
        assert len(mesh.loop_triangles) == sum(doc["accessors"][p["indices"]]["count"]//3 for p in parts), obj.name
        triangles += len(mesh.loop_triangles)
        src = np.concatenate([stream(p["attributes"]["POSITION"],3)[np.unique(stream(p["indices"],1))] for p in parts])
        coords = np.empty(len(mesh.vertices)*3,dtype=np.float32)
        mesh.vertices.foreach_get("co",coords)
        gltf = coords.reshape(-1,3)[:,[0,2,1]].copy()
        gltf[:,2] *= -1
        error = max(cKDTree(src).query(gltf)[0].max(), cKDTree(gltf).query(src)[0].max())
        if error > 1.e-6:
            raise ValueError(f"{obj.name}: vertex drift of {error*1000} mm")
        largest = max(largest,error)
    saved = {sha256(im.packed_file.data).hexdigest() for im in bpy.data.images if im.packed_file}
    for im in doc["images"]:
        v = doc["bufferViews"][im["bufferView"]]
        off = v.get("byteOffset",0)
        assert sha256(binary[off:off+v["byteLength"]]).hexdigest() in saved, im["name"]
    return dict(nodes=len(objects),triangles=triangles,packedSourceImages=len(doc["images"]),
                maxLocalVertexErrorMm=largest*1000,origin="recovered from registered LOD0")


if __name__ == "__main__":
    mode,*args = sys.argv[sys.argv.index("--")+1:]
    if mode == "recover":
        if SOURCE.exists():
            raise FileExistsError(SOURCE)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.addons["io_scene_gltf2"].preferences.KHR_materials_variants_ui = True
        bpy.ops.import_scene.gltf(filepath=str(TARGET),import_pack_images=True,merge_vertices=False)
        verify()
        bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE),compress=True)
    elif mode == "verify":
        result = verify()
        Path(args[0]).write_text(json.dumps(result,indent=2)+"\n")
    else:
        raise ValueError(mode)
