"""Ground the installed rig's contact lighting and bench-standing vacuum accessories."""
import json
from pathlib import Path
from shutil import copyfile

from .surface import SOLE_Y


def prepare(stage):
    stage = Path(stage)
    source = Path(__file__).resolve().parent
    for name in ('contact.png', 'contact.json'):
        copyfile(source/name, stage/'lighting/baked'/name)

    path = stage/'assembly/mounts.json'
    mounts = json.loads(path.read_text())
    # These two accessories are mounted via a deck module, but stand on the bench.
    # The bottle on the holder then inherits its existing child offset.
    for variant in ('QC', 'v10.1.0'):
        vacuum = mounts['links'][f'R03/vacuum/{variant}/vacuum_module_v1']
        for child, port in [('vacuum_control_box','pump'), ('vacuum_carboy_holder','holder')]:
            links = vacuum['R03/vacuum/common/'+child]
            (attachment,) = [link for link in links if link['port'] == port]
            attachment['offset'][2] = SOLE_Y * 1000
    path.write_text(json.dumps(mounts, ensure_ascii=False, indent=1)+'\n')
