"""Use the same application and registry against a directory of separately versioned GLB files."""
import json

FETCH = """
const externalPending = new Map();
async function externalAsset(file, expected) {
  if (!externalPending.has(file)) {
    const task = (async () => {
      if (location.protocol === 'file:') throw Error('按需版请使用本地 HTTP 服务，双击运行请打开离线版。');
      const response = await fetch(new URL(file,document.baseURI));
      if (!response.ok) throw Error('无法读取资产 '+file);
      const data = await response.arrayBuffer();
      if (expected && globalThis.crypto?.subtle) {
        const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),
                                  byte=>byte.toString(16).padStart(2,'0')).join('');
        if (digest !== expected) throw Error('资产版本不符 '+file);
      }
      return data;
    })();
    externalPending.set(file,task);
  }
  try {return await externalPending.get(file);} finally {externalPending.delete(file);}
}
"""


def prepare(stage):
    p=stage/'pack/runtime.js';src=p.read_text()
    hdr='export async function loadHDR() {'
    src=src.replace(hdr,FETCH+'\n'+hdr+"\n  if(index.external)return externalAsset('studio.hdr',index.external.hdr);")
    anchor="  const rec = JSON.parse(new TextDecoder().decode(await openPage(index.models[key])));"
    if src.count(anchor)!=1: raise ValueError('Missing packed model loader')
    src=src.replace(anchor,"  if(index.external)return externalAsset('models/'+key+'.glb',index.models[key]);\n"+anchor)
    p.write_text(src)


def fragment(out,stage,rows,environment):
    index={'external':{'hdr':environment},'models':{r['id']:r['sha256'] for r in rows},
           'catalog':json.loads((stage/'pack/catalog.json').read_bytes()),
           'families':json.loads((stage/'pack/families.json').read_bytes())}
    path=stage/'pack/cache/external.fragment'
    path.write_text('<script type="application/json" id="flex-pack-index">'+
                    json.dumps(index,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+'</script>')
    return path
