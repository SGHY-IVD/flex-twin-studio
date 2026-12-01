"""Build the R08 standalone workbench from its committed, versioned models."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
R08 = ROOT / 'lab08'
R07 = ROOT / 'lab07'
CACHE = R08 / 'pack/cache'

def run(*args, cwd=ROOT):
    subprocess.run([str(arg) for arg in args], cwd=cwd, check=True)

def verify_models():
    manifest = json.loads((ROOT / 'assets-r08.json').read_text(encoding='utf-8'))
    files = set()
    for entry in manifest['assets']:
        path = ROOT / entry['model']
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
            raise SystemExit(f"Model hash mismatch: {entry['id']}")
        files.add(path)
    if len(files) != 129 or files != set((ROOT / 'models').rglob('*.glb')):
        raise SystemExit('The R08 catalogue and committed GLBs differ')
    print(f'{len(files)} model files verified.', flush=True)

def stage_authoring():
    # Older authoring scripts expect these two native scenes at revision-relative paths.
    for revision in ('07','08'):
        name = f'Flex_Lab_Studio_R{revision}.blend'
        dest = ROOT / f'lab{revision}/output' / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        source = ROOT / 'blender' / name
        if dest.exists():
            if hashlib.sha256(dest.read_bytes()).digest() != hashlib.sha256(source.read_bytes()).digest():
                raise SystemExit(f'Authoring copy differs; save or reconcile your edits first: {dest}')
        else:
            shutil.copy2(source, dest)
    seed = R07 / 'pack/cache/assets.fragment'
    with gzip.open(seed.with_suffix('.fragment.gz'),'rb') as src, seed.open('wb') as dst:
        shutil.copyfileobj(src,dst)
    run(sys.executable, R08/'pack/verify.py','--fragment',seed,'--report',R07/'pack/pack-verification.json','--extract',R08/'base/models')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--verify-only',action='store_true')
    mode.add_argument('--authoring-inputs',action='store_true',help='Restore the R07 editing and rebake inputs')
    args = p.parse_args()
    verify_models()
    if args.verify_only: return
    if args.authoring_inputs:
        stage_authoring()
        return
    npm = shutil.which('npm.cmd') or shutil.which('npm')
    if not npm: raise SystemExit('Install Node.js and npm, then run this command again')
    CACHE.mkdir(parents=True,exist_ok=True)
    run(sys.executable,R08/'pack/build.py','--published','--base',ROOT/'models','--report',CACHE/'repacked-report.json')
    run(npm,'ci',cwd=R08)
    run(sys.executable,R08/'ui/build.py')
    run(sys.executable,R08/'pack/verify.py','--fragment',R08/'output/Flex_Lab_R08.html','--models',ROOT/'models','--report',R08/'pack/pack-verification.json')
    print(R08/'output/Flex_Lab_R08.html')

if __name__ == '__main__':
    main()
