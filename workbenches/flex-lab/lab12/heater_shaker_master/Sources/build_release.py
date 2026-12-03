"""Regenerate both Heater-Shaker assemblies, their standalone parts and the offline review."""
from argparse import ArgumentParser, Namespace
from pathlib import Path
from build_contact_review import build as build_viewer
from update_r5 import PREFIX, build as build_meshes

def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, default=Path(__file__).resolve().parent.parent / 'Inputs')
    parser.add_argument('--out', type=Path, default=Path('build'))
    args = parser.parse_args()
    build_meshes([args.inputs / f'HS_GEN1_R4_LOD{i}.glb' for i in range(2)], args.out)
    build_viewer(Namespace(
        lod0=args.out / f'{PREFIX}_LOD0.glb',
        lod1=args.out / f'{PREFIX}_LOD1.glb',
        plate=args.inputs / 'nest_96_wellplate_100ul_pcr_full_skirt.glb',
        plate_offset=(0.0, .02185, 0.0),
        adapter=args.inputs / 'opentrons_96_pcr_adapter.glb',
        adapter_offset=(.0085, .01895, -.0055),
        output=args.out / 'HS_GEN1_R5_Review.html',
    ))

if __name__ == '__main__':
    main()
