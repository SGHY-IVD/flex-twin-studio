"""Measure each object's pixel contribution with and without the enclosure glazing."""
import argparse
import hashlib
from itertools import product
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def projected(bounds, pose):
    """Project recorded world bounds through the photographed, full-frame camera."""
    forward=np.array(pose["target"])-np.array(pose["eye"])
    forward=forward/np.linalg.norm(forward)
    right=np.cross(forward,[0,1,0])
    right=right/np.linalg.norm(right)
    up=np.cross(right,forward)
    vertices=np.array(list(product(*zip(*bounds))))-np.array(pose["eye"])
    depth=vertices@forward
    focal=pose["height"]/(2*np.tan(np.deg2rad(pose["fov"])/2))
    x=pose["width"]/2 + (vertices@right)*focal/depth
    y=pose["height"]/2 - (vertices@up)*focal/depth
    return [float(x.min()),float(y.min()),float(x.max()),float(y.max())]


def compare(folder):
    data=json.loads((folder/"visibility.json").read_text())
    result={"releaseSHA256":data["sha256"],"stage":data["stage"],"views":{}}
    for name,view in data["camera"].items():
        def load(key):
            record=view["frames"][key]
            path=folder/(key+".png")
            if hashlib.sha256(path.read_bytes()).hexdigest()!=record["sha256"]:
                raise ValueError("Changed capture "+str(path))
            return np.asarray(Image.open(path).convert("RGB"),dtype=np.int16)
        def diff(pane,group):
            full=load(f"{name}-{pane}-all")
            absent=load(f"{name}-{pane}-{group}")
            return np.abs(full-absent).max(axis=2)
        groups={k.removeprefix(f"{name}-closed-") for k in view["frames"] if k.startswith(f"{name}-closed-") and not k.endswith("-all")}
        viewstats={}
        result["views"][name]=viewstats
        for group in sorted(groups):
            if f"{name}-hidden-{group}" not in view["frames"]:continue
            a,b=diff("closed",group),diff("hidden",group)
            members=view["frames"][f"{name}-closed-{group}"]["hiddenIds"]
            for id in ["view",*members]:
                box=[0,0,a.shape[1],a.shape[0]]
                if id!="view":
                    rec=next(v for v in view["instances"] if v["id"]==id)
                    limits=projected(rec["world"],view["pose"])
                    box=[max(0,int(np.floor(limits[0]))),max(0,int(np.floor(limits[1]))),
                         min(a.shape[1],int(np.ceil(limits[2]))),min(a.shape[0],int(np.ceil(limits[3])))]
                x0,y0,x1,y1=box
                ac,bc=a[y0:y1,x0:x1],b[y0:y1,x0:x1]
                if not bc.size:continue
                # Use the no-pane silhouette as the reference, and report the independent
                # total over the ROI too so refraction-induced displacement stays explicit.
                mask=bc>=12
                support=int(mask.sum())
                values={"boxXYXY":box,"referencePixels12":support,
                        "closedPixels12":int((ac>=12).sum()),"retentionOnReference":None,
                        "closedEnergy":int(ac.sum()),"hiddenEnergy":int(bc.sum()),
                        "energyRatio":float(ac.sum()/bc.sum()) if bc.sum() else None}
                if id!="view":
                    # Discard pixels inside ANY other toggled object's projected AABB.
                    # This leaves a deliberately conservative set attributable to this asset.
                    exclusive=np.ones(ac.shape,dtype=bool)
                    for other in view["instances"]:
                        if other["id"]==id or other["id"] not in members:continue
                        u0,v0,u1,v1=projected(other["world"],view["pose"])
                        ox0=max(0,int(np.floor(u0))-x0);oy0=max(0,int(np.floor(v0))-y0)
                        ox1=min(x1-x0,int(np.ceil(u1))-x0);oy1=min(y1-y0,int(np.ceil(v1))-y0)
                        if ox0<ox1 and oy0<oy1:exclusive[oy0:oy1,ox0:ox1]=False
                    support_exact=int(((bc>=12)&exclusive).sum())
                    base_energy=int(bc[exclusive].sum())
                    values["exclusive"]={"referencePixels12":support_exact,
                        "closedPixels12":int(((ac>=12)&exclusive).sum()),
                        "energyRatio":float(ac[exclusive].sum()/base_energy) if base_energy else None}
                if support:
                    values["retentionOnReference"]=float((ac[mask]>=12).sum()/support)
                viewstats[group+"/"+id]=values
    (folder/"pixel-contribution.json").write_text(json.dumps(result,indent=2)+"\n")
    return result


def sheet(folder):
    data=json.loads((folder/"visibility.json").read_text())
    paired=[k for k,v in data["camera"].items() if f"{k}-hidden-all" in v["frames"]]
    if not paired:return
    with Image.open(folder/(paired[0]+"-closed-all.png")) as base: w,h=base.size
    canvas=Image.new("RGB",(w*2,(h+24)*len(paired)),"#f4f5ef");draw=ImageDraw.Draw(canvas)
    for i,name in enumerate(paired):
        for j,key in enumerate(["closed","hidden"]):
            img=Image.open(folder/f"{name}-{key}-all.png").convert("RGB")
            x=j*w;y=i*(h+24)
            draw.text((x+8,y+4),f"{name}  |  "+("window installed" if j==0 else "same camera, glazing hidden"),fill="#273a34")
            canvas.paste(img,(x,y+24))
    canvas.save(folder/"paired.jpg",quality=92)
    return canvas


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    args=cli.parse_args()
    result=compare(args.folder)
    sheet(args.folder)
    for view,groups in result["views"].items():
        for key,s in groups.items():print(view,key,s["referencePixels12"],s["closedPixels12"],s["energyRatio"])
