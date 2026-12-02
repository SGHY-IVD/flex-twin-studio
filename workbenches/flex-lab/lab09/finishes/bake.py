"""Supersample periodic height fields, then bake tangent-space normal and roughness tiles."""
from functools import lru_cache
from io import BytesIO

import numpy as np
from PIL import Image


# Visual targets for a 32 mm material tile. Amplitudes are estimates, in micrometres.
# key: seed, X/Y correlation lengths in high-res texels, height RMS, roughness, variation, metallic
FINISHES = {
    "cabinet_enamel": (13, 7, 7, 13, .35, .035, 0),
    "brushed_stainless": (17, 40, 1.1, 4.8, .28, .055, .94),
    "molded_housing": (23, 4.0, 3.2, 7, .40, .035, 0),
    "grip_elastomer": (31, 6, 6, 15, .67, .055, 0),
    "anodized_satin": (37, 15, 3, 4.4, .38, .038, .83),
    "floor_vinyl": (43, 11, 8, 12, .49, .045, 0),
    "wall_eggshell": (47, 6, 6, 10, .66, .030, 0),
    "bottle_polymer": (53, 6, 3.5, 4.0, .38, .025, 0),
    "bench_resin": (59, 10, 8, 5.5, .38, .031, 0),
}
HIGH, LOW = 768, 192


def field(rng, sx, sy):
    noise = rng.standard_normal((HIGH, HIGH))
    x, y = np.fft.rfftfreq(HIGH), np.fft.fftfreq(HIGH)[:, None]
    kernel = np.exp(-2 * np.pi**2 * ((x*sx)**2 + (y*sy)**2))
    filtered = np.fft.irfft2(np.fft.rfft2(noise)*kernel, s=noise.shape, axes=(0, 1))
    return (filtered-filtered.mean()) / filtered.std()


def reduce_area(a):
    step = HIGH // LOW
    return a.reshape(LOW, step, LOW, step).mean(axis=(1, 3))


def png(a):
    out = BytesIO()
    Image.fromarray(np.uint8(np.clip(np.rint(a * 255), 0, 255))).save(out, "PNG", compress_level=9)
    return out.getvalue()


@lru_cache(maxsize=None)
def maps(finish):
    seed, sx, sy, amplitude, rough, variation, metal = FINISHES[finish]
    rng = np.random.default_rng(seed)
    broad = field(rng, sx, sy)
    fine = field(rng, max(1., sx/3), max(1., sy/3))
    height_mm = (broad + .18*fine) * amplitude / 1000
    pitch = 32 / HIGH
    # Image rows increase in the opposite direction to tangent +Y.
    dx = reduce_area(np.roll(height_mm, -1, 1) - np.roll(height_mm, 1, 1)) / (2*pitch)
    dy = reduce_area(np.roll(height_mm, -1, 0) - np.roll(height_mm, 1, 0)) / (2*pitch)
    normal = np.stack([-dx, dy, np.ones_like(dx)], axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    micro = reduce_area(broad*.65 + .35*fine)
    orm = np.stack([np.ones_like(dx), np.clip(rough + variation*micro,.06,.92), np.full_like(dx,metal)],axis=-1)
    return {"normal": png(normal*.5+.5), "orm": png(orm)}
