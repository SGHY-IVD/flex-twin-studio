"""Validate the matched cameras, isolated labware, and write a compact release receipt."""
import argparse
import hashlib
import json
from pathlib import Path
from analyze import compare


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for param in ("before","after","final","result"):cli.add_argument(param,type=Path)
    cli.add_argument("--inspect",type=Path,nargs=2,metavar=("BEFORE","AFTER"))
    cli.add_argument("--default-before",type=Path)
    cli.add_argument("--default-after",type=Path)
    args=cli.parse_args()
    f=[json.loads((folder/'visibility.json').read_text()) for folder in (args.before,args.after)]
    m=[compare(folder) for folder in (args.before,args.after)]
    if f[0]['loaded']!=f[1]['loaded'] or f[0]['default']!=f[1]['default'] or f[0]['errors'] or f[1]['errors']:
        raise ValueError("Unmatched assembly or browser error")
    rows={}
    names={"existing-deep96":"D2-deep","existing-flat96":"C2-flat","existing-tips":"D1-loaded-tiprack",
           f[0]["addedTargets"]["B1Deep"]:"B1-added-deep",f[0]["addedTargets"]["B2Tip"]:"B2-added-tip"}
    for key in ("front","left","oblique"):
        g,h=[x['camera'][key] for x in f]
        if g['pose']!=h['pose']:raise ValueError("Mismatched camera")
        rec={"pose":g['pose'],"objects":{},"closedPNGSHA256":[q['frames'][key+'-closed-all']['sha256'] for q in (g,h)]}
        for id,label in names.items():
            a,b=[v['views'][key]["absent/"+id]["exclusive"] for v in m]
            rec["objects"][label]={"oldClosed":a['closedPixels12'],"newClosed":b['closedPixels12'],
                                    "oldNoGlass":a['referencePixels12'],"newNoGlass":b['referencePixels12'],
                                    "oldRelativeEnergy":round(a['energyRatio'],4) if a['energyRatio'] is not None else None,
                                    "newRelativeEnergy":round(b['energyRatio'],4) if b['energyRatio'] is not None else None}
        for id in ("D2-deep","C2-flat","B1-added-deep"):
            obj=rec["objects"][id]
            if obj['newNoGlass']>=64 and (obj['newRelativeEnergy'] is None or obj['newRelativeEnergy'] < .65):
                raise ValueError(f"{key}, {id}: fixed pane hides the labware")
        rows[key]=rec
    result={"baselinePageSHA256":f[0]['sha256'],"revisedCapturePageSHA256":f[1]['sha256'],
            "finalPageSHA256":hashlib.sha256(args.final.read_bytes()).hexdigest(),
            "posterSHA256":f[1]["poster"]["sha256"],"chromium":f[1]["browser"],
            "note":"Final page differs from the captured revision only in its embedded still poster.",
            "method":"Counts use max(|ΔR|,|ΔG|,|ΔB|) >= 12 in the object's projected bounds after excluding every other toggled object's projected bounds. Energy is the sum of the largest per-pixel channel differences divided by the no-glass reference.",
            "defaultAssemblyRows":len(f[0]['default']),"mountedAssemblyRows":len(f[0]['loaded']),
            "views":rows}
    if args.inspect:
        glb=args.final.parent/"models/R05/device/flex.glb"
        raw=glb.read_bytes()
        model=json.loads(raw[20:20+int.from_bytes(raw[12:16],"little")])
        embedded=[node["extras"]["fdt_instance_id"] for node in model["nodes"] if node.get("extras",{}).get("fdt_instance_id") in ("head","tip_holder","tips","flat96","deep96")]
        if set(embedded)!={"head","tip_holder","tips","flat96","deep96"} or any(node.get("name")=="SHAKER_PLATFORM" for node in model["nodes"]):
            raise ValueError("Unexpected standalone payload")
        inspection=[]
        for folder in args.inspect:
            j=json.loads((folder/"visibility.json").read_text())
            startup=j["camera"]["front"]
            if j["stage"]!="inspect" or j["errors"]:
                raise ValueError("Missing standalone comparison")
            roi=compare(folder)["views"]["front"]
            inspection.append({"pageSHA256":j["sha256"],"testedEmbeddedIDs":[r["id"] for r in startup["instances"]],
                "visiblePixelsClosed":{ident:roi["absent/"+ident]["exclusive"]["closedPixels12"] for ident in ("existing-tips","existing-deep96","existing-flat96")}})
        result["standaloneInspector"]={"asset":"R05/device/flex",
            "scope":"Only the embedded GLB contents, without B1/B2 room additions.","embeddedLabwareAndToolIDs":embedded,"glbSHA256":hashlib.sha256(raw).hexdigest(),"releases":inspection}
    for key,folder in [("before",args.default_before),("after",args.default_after)]:
        if folder is None:continue
        j=json.loads((folder/"visibility.json").read_text())
        if len(j["loaded"])!=8 or j["loaded"]!=j["default"] or j["errors"]:
            raise ValueError("Expected actual default assembly")
        stats=compare(folder)
        result.setdefault("unmodifiedDefault",{})[key]={view:{"D2":q["absent/existing-deep96"]["exclusive"]["closedPixels12"],
                                            "C2":q["absent/existing-flat96"]["exclusive"]["closedPixels12"]}
                                       for view,q in stats["views"].items()}
    args.result.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")


if __name__=="__main__":
    main()
