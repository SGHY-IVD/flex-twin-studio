"""Generate the stage-only semantic catalog using the repository's existing tool."""
from pathlib import Path
import json,re,subprocess,tempfile
from jsonschema import Draft202012Validator
HOME=Path(__file__).resolve().parents[1]
REPO=next(p for p in HOME.parents if (p/'schemas').is_dir())
with tempfile.TemporaryDirectory() as tmp:
 out=Path(tmp)/'catalog.json'
 subprocess.run(['node',str(REPO/'tools/generate-anchor-catalog.mjs'),'--source-root',
                 str((HOME/'GLB').relative_to(REPO)),'--out',str(out)],check=True,cwd=REPO)
 cat=json.loads(out.read_text())
assert not cat['errors'] and not cat['warnings'] and len(cat['assets'])==2
for a in cat['assets']:
 lod=re.search('LOD[01]',a['uri']).group()
 a['uri']='models/modules/flex_thermocycler_gen2_r17_'+lod.lower()+'.glb'
 a['profile']='module'
Draft202012Validator(json.loads((REPO/'schemas/asset-anchor-catalog.schema.json').read_text())).validate(cat)
q=HOME/'QA/anchor-catalog.json';q.write_text(json.dumps(cat,indent=2)+'\n')
with (HOME/'QA/anchor-validator.json').open('w') as f:
 subprocess.run(['node',str(REPO/'tools/validate-anchor-catalog.mjs'),'--catalog',str(q),'--strict','--json'],stdout=f,check=True,cwd=REPO)
