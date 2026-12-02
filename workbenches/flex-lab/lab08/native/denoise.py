"""Denoise linear Cycles output with its original albedo and shading normals. Requires pyoidn and numpy."""
import sys
from pathlib import Path

import numpy as np
import pyoidn

work = Path(sys.argv[1])
color, albedo, normal = (np.load(work / f'{key}.npy') for key in ('color', 'albedo', 'normal'))
np.clip(albedo, 0, 1, out=albedo)
np.clip(normal, -1, 1, out=normal)
result = pyoidn.denoise(color, albedo=albedo, normal=normal, hdr=True, quality='high')
np.save(work / 'result.npy', result)
