"""Check the embedded R10 module library and its state/geometry constraints."""
import argparse
import hashlib
import importlib.util
import json
import math
import sys
from collections import deque
from pathlib import Path

HERE=Path(__file__).resolve().parent
LAB=HERE.parents[1]
sys.path.insert(0,str(LAB))
from lab10.modules.apply import apply, HEATER_LEFT, HEATER_RIGHT, CYCLER, MAGNET
from lab10.modules.clips import node_index, read_track

spec=importlib.util.spec_from_file_location("flex_legacy_pack",LAB/"lab08/pack/build.py")
pack=importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


def check(value,msg):
    if not value:
        raise ValueError(msg)


def track(doc,buf,name,target):
    clip=next(c for c in doc["animations"] if c["name"]==name)
    node=node_index(doc,target)
    channel=next(ch for ch in clip["channels"] if ch["target"]["node"]==node)
    sampling=clip["samplers"][channel["sampler"]]
    return ([r[0] for r in read_track(doc,buf,sampling["input"])],
            read_track(doc,buf,sampling["output"]))


def check_reachability(motion):
    start=tuple(sorted(motion["initialState"].items()))
    queue=deque([start]); seen={start}; played=set()
    while queue:
        state=dict(queue.popleft())
        for row in motion["actions"]:
            if any(state.get(k)!=v for k,v in row["requires"].items()):
                continue
            played.add(row["id"])
            end=tuple(sorted((state|row["sets"]).items()))
            if end not in seen:
                seen.add(end)
                queue.append(end)
    check(played=={r["id"] for r in motion["actions"]},"Unreachable action")
    return len(seen)


def verify_metrics(doc,buf,asset):
    if asset in (HEATER_LEFT,HEATER_RIGHT):
        t,v=track(doc,buf,"R10_HS_Orbit","SHAKER_PLATFORM")
        origin=v[0]
        mid=[(p[0]-origin[0],p[2]-origin[2]) for sec,p in zip(t,v) if .301<sec<1.499]
        radii=[1000*math.hypot(x,z) for x,z in mid]
        check(max(abs(r-1) for r in radii)<1e-4,"Steady orbit radius")
        check(all(x*b-z*a>0 for (x,z),(a,b) in zip(mid,mid[1:])),"Clockwise from above")
        check(v[0]==v[-1] and len({p[1] for p in v})==1,"Home at both ends in fixed-height plane")
        for node,direction in (("LATCH_INBOARD_JAW",1),("LATCH_OUTBOARD_JAW",-1)):
            _,opening=track(doc,buf,"R10_HS_Latch_Open",node)
            _,closing=track(doc,buf,"R10_HS_Latch_Close",node)
            check(opening==list(reversed(closing)),"Latch reversal")
            check(abs((opening[-1][0]-opening[0][0])*1000-direction*3)<1e-4,"Opposed jaw travel")
        carrier=doc["nodes"][node_index(doc,"SHAKER_PLATFORM")]
        children={doc["nodes"][i]["name"] for i in carrier["children"]}
        check({"LABWARE_PLACEMENT_ANCHORS","LABWARE_LATCH"}<=children,"Carrier hierarchy")
        return {"orbitDiameterMm":2,"clockwise":True,"durationS":round(t[-1],3),"steadyRpm":200,"jawStrokeMm":3}
    if asset==CYCLER:
        _,lid=track(doc,buf,"R10_TC_Lid_Open","HEATED_LID_HINGE")
        _,closed=track(doc,buf,"R10_TC_Lid_Close","HEATED_LID_HINGE")
        check(lid==list(reversed(closed)) and abs(2*math.degrees(math.atan2(lid[-1][0],lid[-1][3]))+90)<1e-4,"Lid pose")
        _,seal=track(doc,buf,"R10_TC_Lid_Open","LID_HEATED_FACE_MESH")
        check(lid[1]==lid[0] and seal[1][1]>seal[0][1],"Seal retracts before lid moves")
        _,pulse=track(doc,buf,"R10_TC_Plate_Lift","PLATE_LIFT_MECHANISM")
        check(pulse[0]==pulse[-1],"Lift returns to rest")
        peak=1000*(max(r[1] for r in pulse)-pulse[0][1])
        check(abs(peak-3.5)<1e-4,"Lift stroke")
        return {"lidOpenAngleXDeg":-90,"sealRetractionMm":1.4,"fingerLiftMm":round(peak,3)}
    if asset==MAGNET:
        _,v=track(doc,buf,"Spring_bed_passive_load","SPRING_MOUNTED_BED")
        _,release=track(doc,buf,"R10_Mag_Bed_Release","SPRING_MOUNTED_BED")
        check(v==list(reversed(release)) and abs((v[0][1]-v[-1][1])-.0005)<1e-8,"Passive bed")
        return {"passiveStrokeMm":.5}
    return {}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base",default=LAB/"lab09/out/models",type=Path)
    cli.add_argument("--released",type=Path,help="Compare to the embedded animation/metadata in the integrated GLB")
    cli.add_argument("--report",type=Path)
    args=cli.parse_args()
    manifest=json.loads((LAB/"assets-r08.json").read_text())["assets"]
    result={"sourceCatalogCount":len(manifest),"assets":[]}
    for row in manifest:
        asset=row["id"]
        doc,original=pack.read_glb(args.base/(asset+".glb"))
        old_animations=pack.compact(doc.get("animations",[]))
        count=len(doc.get("animations",[]))
        orig_signature=hashlib.sha256(pack.compact(doc).encode()+original).digest()
        doc,buf=apply(doc,original,asset)
        motion=doc["scenes"][doc.get("scene",0)].get("extras",{}).get("fdt_module_motion")
        if not motion:
            check(orig_signature==hashlib.sha256(pack.compact(doc).encode()+buf).digest(),"Unexpected unrelated change: "+asset)
            continue
        check(pack.compact(doc.get("animations",[])[:count])==old_animations,"Legacy clips changed: "+asset)
        check(buf[:len(original)]==original,"Existing buffer bytes changed: "+asset)
        before=hashlib.sha256(pack.compact(doc).encode()+buf).digest()
        doc,buf=apply(doc,buf,asset)
        check(before==hashlib.sha256(pack.compact(doc).encode()+buf).digest(),"Non-idempotent module: "+asset)
        if args.released:
            actual,actualbuf=pack.read_glb(args.released/(asset+".glb"))
            extra=actual["scenes"][actual.get("scene",0)].get("extras",{})
            check(extra.get("fdt_module_motion")==motion,"Integrated action schema differs: "+asset)
            doc,buf=actual,actualbuf
        states=check_reachability(motion)
        metrics=verify_metrics(doc,buf,asset)
        result["assets"].append({"id":asset,"actions":[a["id"] for a in motion["actions"]],
            "legacyClipCount":count,"clips":[a["name"] for a in doc.get("animations",[])],
            "reachableStates":states,"metrics":metrics})
    result["actionBindings"]=sum(len(e["actions"]) for e in result["assets"])
    result["moduleAssets"]=len(result["assets"])
    result["untouchedCatalogEntries"]=len(manifest)-len(result["assets"])
    if args.report:
        args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print(f"{result['moduleAssets']} modules, {result['actionBindings']} action bindings, {result['untouchedCatalogEntries']} unrelated catalog entries unchanged.")


if __name__=="__main__":
    main()
