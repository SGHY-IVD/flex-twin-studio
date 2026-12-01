"""Collect the offline page and authoring sources, preserving the existing R07/R08 layout."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from shutil import copyfile

root=Path(__file__).resolve().parents[1]
project=root.parent
output=Path('/mnt/data')
output.mkdir(exist_ok=True)
page=root/'output/Flex_Lab_R08.html'
photo=root/'output/Flex_Lab_Product_R08.jpg'
readme=root/'README.md'
source=output/'Flex_Lab_Authoring_R08.zip'
runtime=output/'Flex_Workbench_R08_Offline.zip'

with ZipFile(runtime,'w',ZIP_DEFLATED,compresslevel=6) as bundle:
    bundle.write(page,page.name)
    bundle.write(root/'ui/THIRD_PARTY_LICENSES.txt','THIRD_PARTY_LICENSES.txt')
    bundle.writestr('打开工作台.txt','解压后用桌面 Edge 或 Chrome 打开 Flex_Lab_R08.html。所有数据已嵌入网页。环视可旋转按需选件，第一人称可用 WASD 或方向键移动。\n')
with ZipFile(runtime) as bundle:
    assert bundle.testzip() is None
files=[readme,*[root/s for s in ('package.json','package-lock.json','output/Flex_Lab_Studio_R08.blend','output/Flex_Lab_Product_R08.jpg')]]
for folder in ('ui','materials','lighting','geometry','native','pack','qa','assembly','review'):
    for p in (root/folder).rglob('*'):
        if not p.is_file() or '__pycache__' in p.parts or p.suffix in {'.log','.pyc'}:continue
        rel=p.relative_to(root)
        if folder=='qa' and p.name.startswith('preflight'):continue
        if folder=='geometry' and p.suffix=='.so':continue
        if folder=='pack' and 'cache' in p.parts:continue
        if folder=='review' and (len(rel.parts)>2 or p.suffix not in ['.js','.py','.json']):continue
        if folder=='assembly' and p.name in {'verified.json','verify.mjs','build_catalog.py'}:continue
        files.append(p)
files+= [project/s for s in ('lab07/pack/cache/assets.fragment','lab07/pack/pack-verification.json','lab07/output/Flex_Lab_Studio_R07.blend')]
with ZipFile(source,'w',ZIP_DEFLATED,compresslevel=5) as bundle:
    for p in sorted(set(files)):bundle.write(p,p.relative_to(project))
with ZipFile(source) as bundle:assert bundle.testzip() is None
for p in [page,photo,root/'materials/Flex_R08_Material_Study.jpg']:
    copyfile(p,output/p.name)
print(runtime,runtime.stat().st_size,source,source.stat().st_size)
