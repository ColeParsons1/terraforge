"""Settlement placement for a fantasy-map mode.

Every land cell gets a habitability score from its biome, fresh water
(river, lake or a neighbouring one), coast access and terrain flatness.
Settlements are then picked greedily, best score first, keeping a minimum
great-circle spacing so they spread over the continents.  Deterministic.
"""

import math

from . import hydrology
from .climate import BIOMES

__all__ = ["BIOME_HABITABILITY", "habitability", "place_settlements", "Settlement"]

BIOME_HABITABILITY = {
    "tundra": 0.15, "boreal forest": 0.35, "cold desert": 0.1, "temperate grassland": 0.9,
    "temperate forest": 0.85, "temperate rainforest": 0.6, "hot desert": 0.05, "savanna": 0.6,
    "tropical seasonal forest": 0.6, "tropical rainforest": 0.35, "alpine": 0.05,
}


class Settlement(object):
    __slots__ = ("cell", "x", "y", "lat", "lon", "score", "fresh_water", "coastal", "rank")

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)

    def as_dict(self):
        return dict((k, getattr(self, k)) for k in self.__slots__)


def habitability(world):
    """Score in [0, ~1.6] for every cell; 0 for ocean, lakes and ice."""
    w, h = world.width, world.height
    base = [BIOME_HABITABILITY.get(name, 0.0) for name, _ in BIOMES]
    out = [0.0] * world.size
    for k in range(world.size):
        if world.ocean[k] or world.lake[k]:
            continue
        s = base[world.biome[k]]
        if s <= 0.0:
            continue
        fresh = world.river[k]
        coast = False
        relief = 0.0
        for j, _ in hydrology.neighbors(k, w, h):
            if world.ocean[j]:
                coast = True
            elif world.river[j] or world.lake[j]:
                fresh = True
            relief = max(relief, abs(world.elevation[j] - world.elevation[k]))
        if fresh:
            s += 0.4
        if coast:
            s += 0.25
        s -= min(0.3, relief * 6.0)
        out[k] = max(0.0, s)
    return out


def _unit(lat, lon):
    c = math.cos(lat)
    return (c * math.cos(lon), c * math.sin(lon), math.sin(lat))


def place_settlements(world, count=12, min_spacing_deg=None):
    """Return up to ``count`` settlements, best first.

    ``min_spacing_deg`` (great-circle degrees) defaults to a spacing that
    would tile the land area about ``count`` times over.
    """
    if count < 0:
        raise ValueError("settlement count must be >= 0")
    score = habitability(world)
    if min_spacing_deg is None:
        land = 1.0 - world.ocean_fraction()
        # spherical cap area per settlement ~ land / count of the sphere
        frac = land / max(1, count)
        min_spacing_deg = math.degrees(math.acos(max(-1.0, 1.0 - 2.0 * frac))) * 0.9
    cos_min = math.cos(math.radians(min_spacing_deg))
    order = sorted((k for k in range(world.size) if score[k] > 0.0), key=lambda k: (-score[k], k))
    chosen, pts = [], []
    for k in order:
        if len(chosen) >= count:
            break
        x, y = k % world.width, k // world.width
        lat = world.lats[y]
        lon = (x + 0.5) / world.width * 2.0 * math.pi - math.pi
        p = _unit(lat, lon)
        if any(p[0] * q[0] + p[1] * q[1] + p[2] * q[2] > cos_min for q in pts):
            continue
        nb = [j for j, _ in hydrology.neighbors(k, world.width, world.height)]
        coastal = any(world.ocean[j] for j in nb)
        fresh = bool(world.river[k]) or any(world.river[j] or world.lake[j] for j in nb if not world.ocean[j])
        chosen.append(Settlement(cell=k, x=x, y=y, lat=math.degrees(lat), lon=math.degrees(lon),
                                 score=score[k], fresh_water=fresh, coastal=coastal,
                                 rank=len(chosen) + 1))
        pts.append(p)
    return chosen
