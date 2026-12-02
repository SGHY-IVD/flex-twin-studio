"""Extract independently reusable GLBs and the neutral studio HDR from the R10 offline viewer."""
import argparse
import base64
import gzip
import hashlib
import json
import re
import struct
from pathlib import Path

def unpack(html,out):
    source=html.read_bytes()
    index=json.loads(re.search(rb'<script type="application/json" id="flex-pack-index">(.*?)</script>',source,re.S)[1])
    pages={int(k):v for k,v in re.findall(rb'<script type="application/octet-stream" id="flex-page-(\d+)">([^<]*)</script>',source)}
    def page(k):
        data=base64.b64decode(pages[k],validate=True);size,z=index['pages'][k]
        if z:data=gzip.decompress(data)
        if len(data)!=size:raise ValueError(f'Invalid page {k}')
        return data
    manifest=json.loads(html.with_name('assets-r10.json').read_bytes())
    records={r['id']:r for r in manifest['assets']}
    if records.keys()!=index['models'].keys():raise ValueError('Different manifest and HTML bundle')
    out.mkdir(parents=True,exist_ok=True)
    def save(path,data,expected):
        if hashlib.sha256(data).hexdigest()!=expected:raise ValueError('Checksum differs for '+str(path))
        if path.exists():
            if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError('Existing file differs: '+str(path))
            return
        path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_suffix('.partial');temp.write_bytes(data);temp.replace(path)
    for name,idx in index['models'].items():
        row=records[name];p=Path(row['model'])
        if p.is_absolute() or '..' in p.parts or p.as_posix()!='models/'+name+'.glb':raise ValueError('Invalid GLB path')
        d=json.loads(page(idx));j=d['json'].encode();j+=b' '*(-len(j)%4)
        body=bytearray((d['size']+3)//4*4)
        for n,triples in d['pages']:
            data=page(n)
            for k in range(0,len(triples),3):
                src,dst,length=triples[k:k+3];body[dst:dst+length]=data[src:src+length]
        buf=struct.pack('<4sIII4s',b'glTF',2,28+len(j)+len(body),len(j),b'JSON')+j+struct.pack('<I4s',len(body),b'BIN\x00')+body
        save(out/p,buf,row['sha256'])
    hdr=page(index['hdr'])
    save(out/'studio.hdr',hdr,manifest['studioHDRSha256'])
    print(f"Verified {len(records)} GLBs plus studio.hdr in {out.resolve()}")

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--html',type=Path,default=Path(__file__).with_name('Flex_Lab_R10.html'))
    ap.add_argument('--out',type=Path,default=Path(__file__).resolve().parent)
    args=ap.parse_args();unpack(args.html,args.out)
