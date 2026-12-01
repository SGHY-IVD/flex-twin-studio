"""Restore standalone, byte-reproducible GLBs from R07's self-contained fragment."""
from pathlib import Path
import base64, gzip, hashlib, json, re, struct
HERE=Path(__file__).resolve().parent
def main(fragment,out,hashes):
 data=fragment.read_bytes()
 scripts={k.decode():v.strip() for k,v in re.findall(rb'<script[^>]*\bid="(flex-(?:page-\d+|pack-index))"[^>]*>(.*?)</script>',data,flags=re.S)}
 index=json.loads(scripts.pop('flex-pack-index'));page_cache={}
 def page(key):
  if key not in page_cache:
   meta=index['pages'][int(key)];b=base64.b64decode(scripts['flex-page-'+str(key)])
   page_cache[key]=gzip.decompress(b) if b.startswith(b'\x1f\x8b') else b
  return page_cache[key]
 result={}
 for key,num in index['models'].items():
  rec=json.loads(page(num));js=rec['json'].encode();js+=b' '*(-len(js)%4)
  binary=bytearray(rec['size']);binary+=b'\0'*(-len(binary)%4)
  for num,spans in rec['pages']:
   v=page(num)
   for src,dst,length in zip(spans[::3],spans[1::3],spans[2::3]):binary[dst:dst+length]=v[src:src+length]
  glb=struct.pack('<4sIII4s',b'glTF',2,28+len(js)+len(binary),len(js),b'JSON')+js+struct.pack('<I4s',len(binary),b'BIN\0')+binary
  sig=hashlib.sha256(glb).hexdigest();result[key]=sig
  if hashes:assert sig==hashes[key]['sha256'],key
  dest=out/(key+'.glb');dest.parent.mkdir(exist_ok=True,parents=True);dest.write_bytes(glb)
 print('Verified',len(result),'objects against R07 source hashes',flush=True)
 (out.parent/'rehydration.json').write_text(json.dumps(result,indent=1))
if __name__=='__main__':
 R=HERE.parents[1];main(R/'lab07/pack/cache/assets.fragment',R/'lab08/base/models',json.loads((R/'lab07/pack/pack-verification.json').read_text())['assets'])
