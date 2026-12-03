"""Build both photo-refined Caddy assemblies, including the folded status-lamp corner."""
import argparse
from pathlib import Path
import tempfile

import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'heater_shaker_master'/'Sources'))
from shaker_glb import read, write, compact_binary, part, locate, values
import caddy_lower
import caddy_upper
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"deck_fit"))
from interface import fit as fit_deck
import housing_fit


def part_file(dest, branch):
    stem=dest.stem
    if stem.endswith(('_LOD0','_LOD1')):
        name=f'{stem[:-5]}_{branch}{stem[-5:]}'
    else:
        name=f'{stem}_{branch}'
    return dest.with_stem(name)


def derive_caddy(doc, data):
    name = 'CADDY_DECK_SCREW_POSX_OPTIONAL'
    caddy = doc['nodes'][locate(doc,'CADDY')]
    optional = locate(doc,name)
    # The removable +X deck screw is supplied in the installed assembly.
    children = caddy['children']
    caddy['children'] = [i for i in children if i != optional]
    try:
        return part(doc, data, 'Caddy')
    finally:
        caddy['children'] = children


def build_one(source, dest, panel=None, parts=False, pre_fit=None):
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        if panel is None:
            panel=Path(temp)/'indicator.glb'
            from folded_indicator import build as build_indicator
            build_indicator(source,panel)
        doc,data=read(panel)
        original,raw=read(source)
        for name in ('CADDY_LOWER_TRAY_MESH','CADDY_TOP_FRAME_MESH'):
            def geometry(d,b):
                i=locate(d,name)
                p,=d['meshes'][d['nodes'][i]['mesh']]['primitives']
                return values(d,b,p['attributes']['POSITION']).tobytes()
            if geometry(original,raw)!=geometry(doc,data):
                raise ValueError('The lamp-panel file does not match the source LOD: '+name)

        doc,data=caddy_lower.apply(doc,data)
        doc,data=caddy_upper.apply(doc,data)
        doc,data=housing_fit.align(doc,data)
        doc,data=housing_fit.register_work_surface(doc,data)
        if pre_fit is not None:
            write(pre_fit,doc,data)
        doc,data=fit_deck(doc,data)
        write(dest,doc,data)
        if parts:
            write(part_file(dest,'Caddy'),*derive_caddy(doc,data))
            write(part_file(dest,'Module'),*part(doc,data,'Module'))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--indicator',type=Path,help='Optional already verified folded-panel source of the same LOD')
    p.add_argument('--parts',action='store_true')
    opts=p.parse_args()
    build_one(opts.source,opts.out,opts.indicator,opts.parts)
