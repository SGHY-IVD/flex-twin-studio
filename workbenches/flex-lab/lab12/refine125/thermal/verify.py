"""Check fixed details, mount geometry, draw orientation and moving nodes against R12.4."""
import argparse
from copy import deepcopy
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lab09.build import legacy_pack, validate_gltf
from lab10.build import rest_anchors
from lab11.wide.geometry import values
from lab12.refine125.thermal.surface import BORES, MARK, SHAKER, TARGETS, TEMPERATURE, apply

AUDITED = TEMPERATURE | SHAKER | {
    "R04/shaker/"+name for name in (
        "opentrons_96_deep_well_adapter", "opentrons_96_flat_bottom_adapter", "opentrons_96_pcr_adapter",
        "opentrons_universal_flat_adapter", "opentrons_universal_flat_adapter_type_b",
    )
} | {
    "R04/temperature/"+name for name in (
        "temperature_24_tube_block", "opentrons_96_well_aluminum_block",
        "opentrons_96_deep_well_temp_mod_adapter", "opentrons_aluminum_flat_bottom_plate",
    )
} | {"R04/other/opentrons_calibration_adapter_"+name+"_module" for name in ("heatershaker", "temperature")}


def ray_heights(doc, data, node, x, z):
    """Intersect one vertical ray with every rendered triangle of a tray mesh, in mm."""
    origin = np.asarray(node["translation"])*1000
    heights=[]
    for prim in doc["meshes"][node["mesh"]]["primitives"]:
        points=values(doc,data,prim["attributes"]["POSITION"])*1000+origin
        triangles=points[values(doc,data,prim["indices"]).reshape(-1,3)]
        a=triangles[:,0]
        u,v=triangles[:,1]-a, triangles[:,2]-a
        dx,dz=x-a[:,0],z-a[:,2]
        det=u[:,0]*v[:,2]-u[:,2]*v[:,0]
        ok=abs(det)>1e-8
        s=np.divide(dx*v[:,2]-dz*v[:,0],det,out=np.zeros_like(det),where=ok)
        t=np.divide(u[:,0]*dz-u[:,2]*dx,det,out=np.zeros_like(det),where=ok)
        hit=ok&(s>=-1e-6)&(t>=-1e-6)&(s+t<=1.000001)
        heights.extend((a[:,1]+s*u[:,1]+t*v[:,1])[hit])
    return np.unique(np.round(heights,3))


def verify_asset(aid, original, before, doc, data):
    validate_gltf(doc,data)
    left, right = rest_anchors(original), rest_anchors(doc)
    assert set(left)==set(right)
    for i,(name,matrix) in left.items():
        assert name==right[i][0] and np.allclose(matrix,right[i][1],atol=2e-7,rtol=0),(aid,name)
    assert original.get("animations")==doc.get("animations")
    for clip in original.get("animations",[]):
        for sampler in clip["samplers"]:
            for key in ("input","output"):
                idx=sampler[key]
                assert np.array_equal(values(original,before,idx),values(doc,data,idx))
    assert original.get("skins")==doc.get("skins")

    if aid not in TARGETS:
        return
    assert doc["asset"]["extras"][MARK]
    named={n["name"]:n for n in doc["nodes"]}
    if aid in BORES:
        name,index=BORES[aid]
        prim=doc["meshes"][named[name]["mesh"]]["primitives"][index]
        assert doc["materials"][prim["material"]]["name"]=="R125_THERMAL_MACHINED_BORE"
        for old,new in zip(original["meshes"],doc["meshes"],strict=True):
            for a,b in zip(old["primitives"],new["primitives"],strict=True):
                assert a["attributes"]==b["attributes"] and a["indices"]==b["indices"]
        return

    for name in ("R125_CADDY_POWER_SYMBOL","R125_CADDY_TRAY_DESIGNATION","R125_MODULE_PRINTS"):
        for part in doc["meshes"][named[name]["mesh"]]["primitives"]:
            # Image coordinates go right and down when viewed from the outward surface.
            pos=values(doc,data,part["attributes"]["POSITION"])
            normal=values(doc,data,part["attributes"]["NORMAL"])[0]
            assert np.dot(np.cross(pos[1]-pos[0],pos[3]-pos[0]),normal)<0,(aid,name)
    for index,old in enumerate(original["nodes"]):
        if old.get("name") in {"TEMPERATURE_LCD_WINDOW_MESH", "LCD_DASH_01_MESH", "LCD_DASH_02_MESH"}:
            continue
        for key in ("translation","rotation","scale","matrix","extras"):
            assert old.get(key)==doc["nodes"][index].get(key),(aid,old["name"],key)

    names={i:n["name"] for i,n in enumerate(doc["nodes"])}
    parent={doc["nodes"][j]["name"]:names[i] for i,n in enumerate(doc["nodes"]) for j in n.get("children",[])}
    assert parent["R125_CADDY_POWER_SYMBOL"] in {"CADDY_SWITCH_LEVER_MESH","CADDY_SWITCH_PADDLE_MESH"}
    if aid in SHAKER:
        assert parent["R125_MODULE_PRINTS"]=="MODULE_BODY"
        for n in ("LABWARE_LATCH", "LATCH_INBOARD_JAW", "LATCH_OUTBOARD_JAW", "SHAKER_PLATFORM"):
            assert named[n]==next(node for node in original["nodes"] if node["name"]==n)
        assert parent["R125_SHAKER_UNDERSIDE_TABS"]=="BASE_FOOT_MESH"
        orbit = next(c for c in doc["animations"] if c["name"]=="R10_HS_Orbit")
        sampler, = orbit["samplers"]
        time = values(doc,data,sampler["input"]).ravel()
        track = values(doc,data,sampler["output"])*1000
        steady = track[(time>=.3)&(time<=1.5)]
        assert np.allclose(np.ptp(steady,axis=0),[2,0,2],atol=.001)
        # In an overhead view +X is right and +Z is down.
        ring = steady[:,(0,2)]-steady[:,(0,2)].mean(0)
        assert np.sum(ring[:-1,0]*ring[1:,1]-ring[1:,0]*ring[:-1,1])>0
        return
    assert parent["R125_MODULE_PRINTS"]=="TEMPERATURE_MODULE_BODY"
    assert parent["R125_CADDY_FRAME_SCREWS"]=="CADDY_DECK_FRAME_MESH"
    assert parent["R125_CADDY_TRAY_SCREWS"]=="CADDY_BASE_TRAY_MESH"
    tray=named["CADDY_BASE_TRAY_MESH"]
    for x in (-22,73):
        assert np.allclose(ray_heights(doc,data,tray,x,-43),[-73.94,-71.09],atol=.01)
    assert np.allclose(ray_heights(doc,data,tray,25,-43),[-74.74,-71.09],atol=.01)
    for name in ("LCD_DASH_01_MESH", "LCD_DASH_02_MESH", "R125_TEMPERATURE_DIGIT_PACKAGES"):
        for p in doc["meshes"][named[name]["mesh"]]["primitives"]:
            assert np.min(values(doc,data,p["attributes"]["NORMAL"])[:,1])>.999


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("before",type=Path,help="R12.4 models directory")
    cli.add_argument("--after",type=Path,help="Optional directory of built R12.5 models")
    args=cli.parse_args()
    pack=legacy_pack()
    for aid in sorted(AUDITED):
        old,before=pack.read_glb(args.before/(aid+".glb"))
        doc,data=apply(deepcopy(old),before,aid)
        verify_asset(aid,old,before,doc,data)
        previous=pack.compact(doc)
        same,again=apply(doc,data,aid)
        assert again==data and pack.compact(same)==previous
        if aid not in TARGETS:
            assert data==before and doc==old
        if args.after and aid in TARGETS:
            built,binary=pack.read_glb(args.after/(aid+".glb"))
            verify_asset(aid,old,before,built,binary)
    for host in ("room", "R05/device/flex", "R03/robot/flex_robot_base_deck_rim_r02"):
        source, _=pack.read_glb(args.before/(host+".glb"))
        assert all(n.get("name") not in {"TEMPERATURE_MODULE_BODY","SHAKER_PLATFORM","CADDY_DECK_FRAME_MESH",
                                          "PCR_SOCKET_INNER_LANDS_MESH"} for n in source["nodes"])
    print(f"{len(AUDITED)} assets reviewed; {len(TARGETS)} refined; 3 host assemblies checked.")


if __name__=="__main__":
    main()
