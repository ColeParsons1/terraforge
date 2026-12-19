"""World generation pipeline: plates + noise -> elevation -> climate ->
hydrology -> biomes."""

import math

from . import climate, erosion, hydrology, koppen
from .seasons import EARTH_TILT
from .noise import Perlin3, fbm_sphere_grid
from .tectonics import generate_plates

__all__ = ["World", "generate_world"]


class World(object):
    """A generated planet on an equirectangular ``width x height`` grid.

    All per-cell fields are row-major lists of length ``width * height``.
    """

    def __init__(self, **fields):
        self.__dict__.update(fields)

    @property
    def size(self):
        return self.width * self.height

    def lat(self, j):
        return self.lats[j]

    def area_weight(self, k):
        """Relative surface area of cell ``k`` (cells shrink toward the poles)."""
        return math.cos(self.lats[k // self.width])

    def ocean_fraction(self):
        """Fraction of the planet's surface area under water."""
        total = sum(math.cos(lat) for lat in self.lats) * self.width
        wet = sum(self.area_weight(k) for k in range(self.size) if self.ocean[k])
        return wet / total

    def biome_areas(self):
        """Area-weighted surface fraction of each biome (sums to 1)."""
        areas = [0.0] * len(climate.BIOMES)
        for k, b in enumerate(self.biome):
            areas[b] += self.area_weight(k)
        total = sum(areas)
        return [a / total for a in areas]

    def koppen_areas(self):
        """Area-weighted surface fraction of each Koppen class (index 0 = ocean)."""
        areas = [0.0] * len(koppen.KOPPEN)
        for k, c in enumerate(self.koppen):
            areas[c] += self.area_weight(k)
        total = sum(areas)
        return [a / total for a in areas]

    def biome_counts(self):
        counts = [0] * len(climate.BIOMES)
        for b in self.biome:
            counts[b] += 1
        return counts

    def summary(self):
        land = [k for k in range(self.size) if not self.ocean[k]]
        rivers = sum(self.river)
        lakes = sum(self.lake)
        t_land = [self.temperature[k] for k in land] or [0.0]
        return {
            "seed": self.seed,
            "width": self.width,
            "height": self.height,
            "ocean_fraction": self.ocean_fraction(),
            "sea_level": self.sea_level,
            "plates": len(self.plates.plates),
            "continental_plates": sum(1 for p in self.plates.plates if p.continental),
            "river_cells": rivers,
            "lake_cells": lakes,
            "land_temp_min": min(t_land),
            "land_temp_max": max(t_land),
            "max_accumulation": max(self.accumulation),
        }

    def report(self):
        """JSON-ready description: generation parameters, the summary and the
        area share of every biome and Koppen class."""
        counts = self.biome_counts()
        areas = self.biome_areas()
        kareas = self.koppen_areas()
        return {
            "params": {"seed": self.seed, "width": self.width, "height": self.height,
                       "ocean_fraction": self.ocean_target, "plates": len(self.plates.plates),
                       "tilt": self.tilt, "erosion_steps": self.erosion_steps,
                       "weathering_steps": self.weathering_steps},
            "summary": self.summary(),
            "biomes": [{"name": name, "cells": counts[k], "area": areas[k]}
                       for k, (name, _) in enumerate(climate.BIOMES)],
            "koppen": [{"code": code, "area": kareas[k]}
                       for k, (code, _) in enumerate(koppen.KOPPEN) if kareas[k] > 0],
        }


def _normalize(values):
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    return [(v - lo) / span for v in values]


def generate_world(seed=42, width=256, height=None, ocean_fraction=0.62, n_plates=14,
                   river_cells=None, erosion_steps=0, weathering_steps=0, tilt=EARTH_TILT):
    """Generate a complete world.  Deterministic for a given seed and size.

    ``erosion_steps`` > 0 carves river valleys into the land with stream-power
    incision (driven by the first-pass rainfall) before climate and hydrology
    are computed on the eroded terrain.  ``weathering_steps`` > 0 then lets
    over-steep land slide downslope (thermal weathering, land mass conserved).
    ``tilt`` (degrees) drives the seasonal cycle behind the Koppen classes.
    """
    if height is None:
        height = max(8, width // 2)
    if not 0.0 <= tilt <= 60.0:
        raise ValueError("axial tilt must be between 0 and 60 degrees")
    if width < 16 or height < 8:
        raise ValueError("world too small (minimum 16x8)")
    if not 0.0 < ocean_fraction < 1.0:
        raise ValueError("ocean_fraction must be between 0 and 1")
    n = width * height
    lats = [math.pi / 2.0 - (j + 0.5) / height * math.pi for j in range(height)]

    # 1. elevation: plate crust + boundary uplift + fractal detail
    plates = generate_plates(width, height, seed, n_plates)
    detail = fbm_sphere_grid(Perlin3(seed), width, height, frequency=1.8, octaves=6, gain=0.52)
    fine = fbm_sphere_grid(Perlin3(seed + 1000003), width, height, frequency=7.0, octaves=3, gain=0.5)
    raw = [plates.base[k] + plates.uplift[k] + 0.42 * detail[k] + 0.07 * fine[k] for k in range(n)]
    elev = _normalize(raw)
    # area-weighted quantile: equirectangular cells shrink by cos(latitude)
    weights = [math.cos(lats[j]) for j in range(height)]
    order = sorted(range(n), key=elev.__getitem__)
    target = ocean_fraction * sum(weights) * width
    acc = 0.0
    sea_level = elev[order[-1]]
    for k in order:
        acc += weights[k // width]
        if acc >= target:
            sea_level = elev[k]
            break
    ocean = [e <= sea_level for e in elev]

    if erosion_steps:
        t0 = climate.temperature_grid(elev, sea_level, width, height, lats)
        m0 = climate.moisture_grid(elev, ocean, sea_level, width, height, lats, t0)
        rain0 = [0.0 if ocean[k] else 0.05 + m0[k] for k in range(n)]
        elev = erosion.stream_power_incision(elev, width, height, ocean, rain0, sea_level,
                                             steps=erosion_steps)
    if weathering_steps:
        elev = erosion.thermal_weathering(elev, width, height, ocean, steps=weathering_steps)

    # 2. climate
    temperature = climate.temperature_grid(elev, sea_level, width, height, lats)
    moisture = climate.moisture_grid(elev, ocean, sea_level, width, height, lats, temperature)

    # 3. hydrology driven by the moisture field as rainfall
    rain = [0.0 if ocean[k] else 0.05 + moisture[k] for k in range(n)]
    frozen = [t < -10.0 for t in temperature]
    hyd = hydrology.compute_hydrology(elev, width, height, ocean, rain, river_cells, frozen)

    # rivers and lakes moisten their banks
    wet = list(moisture)
    for k in range(n):
        if hyd.river[k] or hyd.lake[k]:
            for j, _ in hydrology.neighbors(k, width, height):
                if not ocean[j]:
                    wet[j] = min(1.0, wet[j] + 0.08)
            wet[k] = min(1.0, wet[k] + 0.12)
    moisture = wet

    # 4. biomes
    biome = climate.classify_biomes(temperature, moisture, elev, sea_level)
    kop = koppen.koppen_grid(elev, moisture, ocean, sea_level, width, height, lats, tilt)

    return World(seed=seed, width=width, height=height, lats=lats, elevation=elev,
                 sea_level=sea_level, ocean=ocean, temperature=temperature, moisture=moisture,
                 rain=rain, filled=hyd.filled, downstream=hyd.down,
                 accumulation=hyd.accumulation, river=hyd.river, lake=hyd.lake,
                 river_threshold=hyd.threshold, biome=biome, plates=plates,
                 plate_id=plates.plate_id, erosion_steps=erosion_steps,
                 weathering_steps=weathering_steps, tilt=tilt, koppen=kop,
                 ocean_target=ocean_fraction)
