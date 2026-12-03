"""Common black paint recipe and printable base-color artwork in sRGB."""
import json
from pathlib import Path
import numpy as np
from PIL import Image

CATALOG = Path(__file__).resolve().parents[4]/'assets/material-archetypes/flex-surface-catalog.json'
TOKEN = 'flex.paint.black'
LOOK = next(t['appearance'] for t in json.loads(CATALOG.read_text())['tokens'] if t['id']==TOKEN)
TILE = Path(__file__).with_name('flex_black_powder.png')


def bake():
    rgb = list(bytes.fromhex(LOOK['color'][1:]))
    noise = np.random.default_rng(9).normal(0, 2.2, (64, 64, 1))
    Image.fromarray(np.uint8(np.clip(rgb+noise,0,255))).save(TILE)


def coated_sheet(length, width):
    tile=np.asarray(Image.open(TILE).convert('RGB'))
    density=tile.shape[0]/LOOK['grainTileMm']
    w,h=round(length*density),round(width*density)
    return Image.fromarray(np.tile(tile,((h+63)//64,(w+63)//64,1))[:h,:w])


if __name__=='__main__':
    bake()
