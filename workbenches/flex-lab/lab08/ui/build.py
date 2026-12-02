"""Bundle the pinned renderer and its baked scene into a portable, single HTML document."""
import argparse
import base64
import json
import subprocess
import tempfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
ui=root/'ui'
light=root/'lighting/baked'
parser=argparse.ArgumentParser()
parser.add_argument('--review',action='store_true')
parser.add_argument('--pack',type=Path,default=root/'pack/cache/assets.fragment')
parser.add_argument('--photo',type=Path,default=root/'output/Flex_Lab_Product_R08.jpg')
parser.add_argument('--poster',type=Path)
args=parser.parse_args()
payload=lambda path:base64.b64encode(path.read_bytes()).decode('ascii')
rig=json.loads((light/'rig.json').read_text())
probes={key:{'origin':item['position'],'box':[item['boundsMin'],item['boundsMax']]} for key,item in rig['probes'].items()}
out=root/('review/R08.review.html' if args.review else 'output/Flex_Lab_R08.html')
with tempfile.TemporaryDirectory() as temp:
    js=Path(temp)/'workbench.js'
    subprocess.run(['node',str(ui/'bundle.cjs'),str(js)]+(['--review'] if args.review else []),check=True)
    parts={
        '/*STYLE*/':(ui/'style.css').read_text(),
        '<!--ASSET_PACK-->':args.pack.read_text(),
        'CHAMBER_HDR':payload(light/'chamber.hdr'),
        'ROOM_PROBE':payload(light/'room.hdr'),
        'GLASS_PROBE':payload(light/'glass.hdr'),
        'CONTACT_MAP':'data:image/png;base64,'+payload(light/'contact.png'),
        'ATLAS_DATA':'data:image/png;base64,'+payload(light/'indirect.png'),
        'PROBE_SETTINGS':json.dumps(probes),
        'POSTER_SRC':'data:image/jpeg;base64,'+payload(args.poster or args.photo),
        'PRODUCT_SRC':'data:image/jpeg;base64,'+payload(args.photo),
        '/*APP_BUNDLE*/':js.read_text().replace('</script','<\\/script'),
    }
    page=(ui/'index.html').read_text()
    for key,value in parts.items():
        assert page.count(key)==1,key
        page=page.replace(key,value)
    out.write_text(page)
print(out,out.stat().st_size)
