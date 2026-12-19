"""Raster exports: PNG images of any map layer and a 16-bit PGM heightmap.

PNGs are written with ``zlib`` only (8-bit RGB, one pixel per cell) and use
the same palettes as the viewer for biomes and Koppen classes.
"""

import struct
import zlib

from .climate import BIOMES
from .koppen import KOPPEN

__all__ = ["LAYERS", "layer_rgb", "png_bytes", "write_png", "heightmap_pgm", "write_heightmap"]

LAYERS = ("biome", "koppen", "elevation", "temperature", "moisture", "plate")


def _hex(c):
    return (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16))


def _ramp(stops, t):
    t = min(1.0, max(0.0, t))
    x = t * (len(stops) - 1)
    i = min(len(stops) - 2, int(x))
    f = x - i
    a, b = stops[i], stops[i + 1]
    return tuple(int(round(a[c] + (b[c] - a[c]) * f)) for c in range(3))


_OCEAN = ((8, 24, 58), (22, 66, 128), (66, 135, 196))
_LAND = ((64, 128, 72), (140, 170, 90), (205, 190, 120), (150, 115, 80), (120, 110, 105), (245, 245, 245))
_TEMP = ((49, 54, 149), (69, 117, 180), (171, 217, 233), (254, 224, 144), (244, 109, 67), (165, 0, 38))
_MOIST = ((140, 81, 10), (216, 179, 101), (246, 232, 195), (128, 205, 193), (1, 133, 113), (1, 70, 54))
_RIVER = (40, 110, 210)
_LAKE = (52, 120, 196)


def _elev_rgb(world, k):
    e, sea = world.elevation[k], world.sea_level
    if world.ocean[k]:
        return _ramp(_OCEAN, e / sea if sea > 0 else 0.0)
    return _ramp(_LAND, (e - sea) / (1.0 - sea) if sea < 1.0 else 0.0)


def layer_rgb(world, layer, rivers=True):
    """List of ``(r, g, b)`` per cell for ``layer`` (one of ``LAYERS``)."""
    if layer not in LAYERS:
        raise ValueError("unknown layer %r (choose from %s)" % (layer, ", ".join(LAYERS)))
    bcol = [_hex(c) for _, c in BIOMES]
    kcol = [_hex(c) for _, c in KOPPEN]
    out = []
    for k in range(world.size):
        if layer == "biome":
            b = world.biome[k]
            c = _elev_rgb(world, k) if world.ocean[k] and b != 2 else bcol[b]
        elif layer == "koppen":
            c = _elev_rgb(world, k) if world.ocean[k] else kcol[world.koppen[k]]
        elif layer == "elevation":
            c = _elev_rgb(world, k)
        elif layer == "temperature":
            c = _ramp(_TEMP, (world.temperature[k] + 40.0) / 80.0)
        elif layer == "moisture":
            c = (30, 60, 110) if world.ocean[k] else _ramp(_MOIST, world.moisture[k])
        else:
            p = world.plate_id[k]
            cont = world.plates.plates[p].continental
            # golden-angle hues, as in the viewer; brighter for continents
            h = (p * 137.5) % 360 / 60.0
            v = 0.75 if cont else 0.45
            x = v * (1 - abs(h % 2 - 1))
            r, g, b = [(v, x, 0), (x, v, 0), (0, v, x), (0, x, v), (x, 0, v), (v, 0, x)][int(h) % 6]
            c = (int(r * 255), int(g * 255), int(b * 255))
        if rivers and layer != "plate":
            if world.lake[k]:
                c = _LAKE
            elif world.river[k]:
                c = _RIVER
        out.append(c)
    return out


def _chunk(tag, data):
    body = tag + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def png_bytes(width, height, rgb, scale=1):
    """Encode row-major ``(r, g, b)`` pixels as an 8-bit RGB PNG, each cell
    drawn as a ``scale`` x ``scale`` block."""
    if scale < 1 or scale > 16:
        raise ValueError("PNG scale must be between 1 and 16")
    raw = bytearray()
    for j in range(height):
        line = bytearray()
        for i in range(width):
            line.extend(bytes(rgb[j * width + i]) * scale)
        for _ in range(scale):
            raw.append(0)          # filter type: none
            raw.extend(line)
    header = struct.pack(">IIBBBBB", width * scale, height * scale, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header) +
            _chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + _chunk(b"IEND", b""))


def write_png(path, world, layer="biome", scale=1, rivers=True):
    data = png_bytes(world.width, world.height, layer_rgb(world, layer, rivers), scale)
    with open(path, "wb") as fh:
        fh.write(data)
    return len(data)


def heightmap_pgm(world):
    """Binary 16-bit PGM (P5, maxval 65535, big-endian) of the elevation,
    one pixel per cell -- loads in GIMP, Blender and most terrain tools."""
    vals = [max(0, min(65535, int(round(e * 65535)))) for e in world.elevation]
    header = ("P5\n# terraforge seed %d, sea level %.6f\n%d %d\n65535\n"
              % (world.seed, world.sea_level, world.width, world.height)).encode("ascii")
    return header + struct.pack(">%dH" % len(vals), *vals)


def write_heightmap(path, world):
    data = heightmap_pgm(world)
    with open(path, "wb") as fh:
        fh.write(data)
    return len(data)
