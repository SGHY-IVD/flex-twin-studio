"""Verify every restored asset with unchanged geometry, UV, base colour and renderer-facing state."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image

from surface import patch, MAPS, FINISHES
from cavity import target, array, baked, geometry


def flat_worktop_uv_mm(document, binary):
    def array(index):
        a = document["accessors"][index]
        view = document["bufferViews"][a["bufferView"]]
        dt = np.dtype({5121:"u1", 5123:"<u2", 5125:"<u4", 5126:"<f4"}[a["componentType"]])
        n = {"SCALAR":1, "VEC2":2, "VEC3":3}[a["type"]]
        return np.ndarray((a["count"],n), dtype=dt, buffer=binary,
                          offset=view.get("byteOffset",0)+a.get("byteOffset",0),
                          strides=(view.get("byteStride", n*dt.itemsize),dt.itemsize))
    largest_area, size_mm = 0, None
    for mesh in document.get("meshes", []):
        for primitive in mesh["primitives"]:
            mat = document["materials"][primitive["material"]]
            if mat.get("extras", {}).get("material_key") != "lab_worktop":
                continue
            channel = mat["normalTexture"].get("texCoord",0)
            ids = array(primitive["indices"]).reshape(-1,3)
            xyz = array(primitive["attributes"]["POSITION"])[ids]
            uv = array(primitive["attributes"][f"TEXCOORD_{channel}"])[ids]
            area = np.linalg.norm(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]),axis=1)
            i = int(np.argmax(area))
            if area[i] > largest_area:
                du, dv = uv[i,1]-uv[i,0], uv[i,2]-uv[i,0]
                uv_area = abs(du[0]*dv[1] - du[1]*dv[0])
                size_mm = float(1000 * np.sqrt(area[i]/uv_area))
                largest_area = float(area[i])
    return size_mm


def verify(folder):
    affected = Counter()
    coords = set()
    cavities = Counter()
    worktop_uv = {}
    tested = []
    for path in sorted(folder.rglob("*.glb")):
        original = path.read_bytes()
        length = struct.unpack_from("<I", original, 12)[0]
        before = json.loads(original[20:20+length])
        binary = original[28+length:]
        if path.stem in ("wash_worktop","instrument_worktop"):
            worktop_uv[path.stem] = round(flat_worktop_uv_mm(before,binary),2)
            assert abs(worktop_uv[path.stem]-96) < .05
        after, result = patch(deepcopy(before), binary, path.name)
        length_before = before["buffers"][0]["byteLength"]
        assert result[:length_before] == binary[:length_before]
        for key in ("nodes", "skins", "animations", "scenes", "cameras"):
            assert before.get(key) == after.get(key), (path, key)
        assert len(before["meshes"]) == len(after["meshes"])
        for o, m in zip(before["meshes"],after["meshes"]):
            for a, b in zip(o["primitives"], m["primitives"]):
                om = before["materials"][a["material"]]
                kind = target(o,om)
                if not kind:
                    assert a == b
                    continue
                original_atts = a["attributes"]
                assert all(b["attributes"][k] == n for k,n in original_atts.items())
                assert b["indices"] == a["indices"]
                assert set(b["attributes"]) - set(original_atts) == {"TEXCOORD_1"}
                mat = after["materials"][b["material"]]
                assert mat["occlusionTexture"]["texCoord"] == 1 and 0.5 < mat["occlusionTexture"]["strength"] < 0.9
                dg,_,_,_ = geometry(before,binary,a)
                uv = array(after,result,b["attributes"]["TEXCOORD_1"])
                vis = (uv[:,0].astype(float)/65535*256-.5).round().astype("u1")
                assert np.array_equal(vis,baked()[dg]) and np.ptp(vis)>100
                cavities[kind] += 1
        for field in ("images", "textures", "samplers", "bufferViews", "accessors"):
            assert after.get(field, [])[:len(before.get(field, []))] == before.get(field, [])
        for old, mat in zip(before.get("materials", []), after.get("materials", [])):
            profile = mat.get("extras", {}).get("material_key")
            if profile not in (*FINISHES, "flex_polycarbonate"):
                if profile=="well_pp" and mat.get("extras",{}).get("R08CavityAmbientVisibility"):
                    for key,val in old.items():
                        if key not in ("extras","occlusionTexture"):assert mat[key] == val
                else:
                    assert mat == old
                continue
            assert mat["name"] == old["name"]
            if profile != "tip_pp":
                assert mat.get("occlusionTexture") == old.get("occlusionTexture")
            pbr = mat["pbrMetallicRoughness"]
            assert pbr.get("baseColorTexture") == old["pbrMetallicRoughness"].get("baseColorTexture")
            affected[profile] += 1
            for slot in ("normalTexture","metallicRoughnessTexture"):
                binding = mat.get(slot) or pbr.get(slot)
                if not binding:
                    continue
                source_binding = old.get(slot) or old["pbrMetallicRoughness"][slot]
                for channel in ["texCoord", "extensions"]:
                    assert source_binding.get(channel) == binding.get(channel)
                coords.add(binding.get("texCoord",0))
                texture = after["textures"][binding["index"]]
                assert texture.get("sampler") == before["textures"][source_binding["index"]].get("sampler")
                img = after["images"][texture["source"]]
                view = after["bufferViews"][img["bufferView"]]
                offset = view.get("byteOffset",0)
                assert offset % 4 == 0 and img["name"].startswith("R08_")
                assert result[offset:offset+view["byteLength"]] == (MAPS / (img["name"][4:]+".png")).read_bytes()
            if profile == "tip_pp":
                assert mat["alphaMode"] == "OPAQUE" and not mat["doubleSided"]
                assert "KHR_materials_transmission" not in mat["extensions"]
            if profile == "flex_polycarbonate":
                assert mat["extensions"]["KHR_materials_ior"]["ior"] == 1.58 and mat["alphaMode"] == "OPAQUE"
        repeated, repeated_binary = patch(deepcopy(after), result, path.name)
        assert repeated == after and repeated_binary == result
        tested.append(str(path.relative_to(folder)))
    maps = json.loads((MAPS/"manifest.json").read_text())["maps"]
    for name, meta in maps.items():
        a = np.array(Image.open(MAPS / name))
        if "_orm" in name:
            assert np.all(a[:,:,0] == 255)
            assert np.all(a[:,:,2] == round(255*meta["metallic"]))
            assert abs(np.median(a[:,:,1])/255 - meta["roughness_p5_p50_p95"][1]) < .003
        else:
            n = a / 127.5 - 1
            assert np.abs(np.linalg.norm(n,axis=2)-1).max() < .008
    return {"asset_count":len(tested), "materials_patched":dict(affected), "preserved_texture_coordinate_sets":sorted(coords), "physical_worktop_uv_tile_mm":worktop_uv, "checked_map_count":len(maps), "cavity_primitive_occurrences":dict(cavities), "unchanged":"nodes, geometric triangle and vertex data, skins, animation, original accessors and bytes, samplers, base color and existing room AO", "idempotent":True}


if __name__ == "__main__":
    ag = argparse.ArgumentParser()
    ag.add_argument("assets",type=Path)
    print(json.dumps(verify(ag.parse_args().assets),indent=2))
