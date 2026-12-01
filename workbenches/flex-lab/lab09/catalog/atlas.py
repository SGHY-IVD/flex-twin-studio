"""Embed every fixed-camera pair in one network-independent, searchable review file."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageChops

HERE=Path(__file__).resolve().parent


def encode(path):
    return base64.b64encode(path.read_bytes()).decode('ascii')


def pixel_delta(before,after):
    with Image.open(before) as left, Image.open(after) as right:
        if left.size!=right.size or left.mode!='RGB' or right.mode!='RGB':
            raise ValueError(f'Inconsistent frame {before}')
        r,g,b=ImageChops.difference(left,right).split()
        counts=ImageChops.lighter(ImageChops.lighter(r,g),b).histogram()
        return round(100*sum(counts[9:])/sum(counts),2)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline',type=Path)
    parser.add_argument('revision',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--catalog',type=Path,default=HERE/'catalog.json')
    args=parser.parse_args()
    catalog=json.loads(args.catalog.read_text())
    signatures=json.loads((args.revision/'render-inputs.json').read_text())
    baseline_views=json.loads((args.baseline/'cameras.json').read_text())
    revision_views=json.loads((args.revision/'cameras.json').read_text())
    data={'references':catalog['references'],'assets':[]}
    for item in catalog['assets']:
        idx=item['index']; aid=item['id']
        if (item['r09']['sha256']!=signatures[aid]['glb']
            or signatures[aid]['camera']!=baseline_views[aid] or revision_views[aid]!=baseline_views[aid]):
            raise ValueError(f'Render or camera does not match final asset: {aid}')
        row={k:item[k] for k in ('id','title','family','evidenceScope','productGroup','references','reviewObservation','revisionObservation','nextVisualCheck','motion')}
        row['changed']=item['r09']['glbChanged']
        row['revision']=item['r09']
        pairs=[[d/f'{idx:03}-{v}.jpg' for d in (args.baseline,args.revision)] for v in (0,1)]
        row['pixelDeltaPercent']=[pixel_delta(*pair) for pair in pairs]
        row['images']=[[encode(path) for path in pair] for pair in pairs]
        second=baseline_views[aid][1];row['viewNames']=(['室内全景','主机近景'] if aid=='room' else
            ['斜上视角 A','底部斜视 B' if second['eye'][1]<second['at'][1] else '反侧斜上 B'])
        data['assets'].append(row)
    page=(HERE/'atlas.html.in').read_text()
    blob=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(page.replace('/*CATALOG*/',blob))
    print(args.output,args.output.stat().st_size,hashlib.sha256(args.output.read_bytes()).hexdigest())


if __name__=='__main__':
    main()
