# terraforge

Procedural planet generator: fractal elevation, toy plate tectonics, hydrology, climate
bands and Whittaker biomes, rendered to an interactive single-file HTML map. Pure Python
3.9 standard library, no dependencies.

## Overview

terraforge builds a whole planet on an equirectangular grid (width x width/2) in a few
seconds:

1. **Plates and elevation.** Spherical Voronoi plates (with noise-warped boundaries) are
   continental or oceanic and rotate about random Euler poles. Converging boundaries push
   up mountain ranges; that crust is combined with 3-D fractal Perlin noise sampled on the
   unit sphere (so the map wraps east-west with no seam) and normalised to [0, 1]. Sea
   level is chosen so a target fraction of the *surface area* is ocean.
2. **Climate.** Temperature falls with latitude and with altitude (lapse rate). Moisture
   comes from air that picks up humidity over the ocean and is carried along each row by
   the prevailing wind for its latitude band (trade winds, westerlies, polar easterlies),
   raining out over land and much faster on windward slopes, which leaves rain shadows.
   It is blended with the classic wet-equator / dry-30-degree circulation pattern.
3. **Hydrology.** Depressions are priority-flood filled so every land cell drains, D8
   steepest-descent flow directions are computed, and rainfall is accumulated downstream.
   Cells with a large enough catchment become rivers; deep filled pits become lakes.
4. **Biomes.** A Whittaker-style lookup on temperature and moisture assigns one of 15
   biomes (oceans, sea ice, ice sheet, tundra, boreal forest, deserts, grassland, forests,
   savanna, rainforests, alpine).

The committed [`world.html`](world.html) is seed 42 at 256x128.

## Features implemented

| Module | Contents |
| --- | --- |
| `terraforge/noise.py` | Seeded improved Perlin noise in 3-D, fBm, sphere sampling helpers |
| `terraforge/tectonics.py` | Plates (continental/oceanic, Euler-pole rotation), warped spherical Voronoi, convergence-driven boundary uplift, softened crust steps |
| `terraforge/hydrology.py` | Priority-flood depression filling, D8 flow directions, flow accumulation, river and lake masks (east-west wrap, closed poles) |
| `terraforge/climate.py` | Latitude + lapse-rate temperature, wind-band moisture sweep with orographic rain shadows, Whittaker biome table and colours |
| `terraforge/world.py` | `generate_world()` pipeline and the `World` object (area-weighted ocean fraction and biome areas, summary) |
| `terraforge/viewer.py` | `world.html`: one byte per cell per layer (base64), toggleable layers, overlays, legend, hover readout |
| `terraforge/cli.py` | `generate` command with stats table and optional ASCII preview |

## Requirements

* Python 3.9+ (tested with 3.9.6), standard library only.
* A modern browser for `world.html`.

## Usage

From the repository root:

```
$ python3 -m terraforge generate --seed 42 --size 256 --out world.html --ascii 64
terraforge: seed 42, 256x128 cells, generated in 5.9s
plates: 14 (6 continental)   ocean: 62.0%   sea level: 0.372
rivers: 682 cells   lakes: 448 cells   land temperature: -32.1 .. 29.9 C
biomes (area-weighted share of the surface):
    biome                      cells    area
  . deep ocean                 17183   59.2%
  % cold desert                 2048    8.4%
  # ice sheet                   4938    5.2%
  " temperate grassland          989    4.5%
  , tundra                      1562    4.1%
  ^ boreal forest               1003    3.5%
  ' temperate forest             751    3.3%
  @ tropical rainforest          644    3.0%
  - shallow sea                  646    2.0%
  & tropical seasonal forest     422    2.0%
  + savanna                      335    1.6%
  ; temperate rainforest         263    1.0%
  A alpine                       224    1.0%
  : sea ice                     1700    0.8%
  * hot desert                    60    0.3%
::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::
#####################-.......................................--#
################,,,-...........................................,
,,,,,,,,,,,,,~,,,^-.............................................
..^^%%~^~%^%,%%^%%'.............................................
....'%~%"~%%%%%%,%'.............................................
....+"~%%%%,AA%%%"&................"'-..........................
.....&""~"AA"'&~&@.......--..---'&++++"@@@......................
.....'""AA^''@@-....&""""""~;@"'+~&+'&&@@@@@....................
.....^AA^;@..........""~""^^""""""++""'~++&+&@..................
......................"%%%%%%%%%%%%%~%%%%%%+%%''................
.........................'^%%%%~%~~%%""%%%%"%%%%&...............
.........................^^^%%%^^%%~^^^%%'"''~'~%-..............
...-.....................^,,,,,,,~,,,,,,,,~,,,,^,,^.............
--......................,#####################~~#~#~~##,.....---
##::::::::::::::::::::##########################################
wrote world.html (268.8 KB)
```

(`~` in the ASCII preview marks rivers and lakes.)

Options:

| Flag | Default | Meaning |
| --- | --- | --- |
| `--seed N` | 42 | world seed (fully deterministic) |
| `--size N` | 256 | map width in cells; height is half of it |
| `--ocean F` | 0.62 | fraction of the surface area under water |
| `--plates N` | 14 | number of tectonic plates |
| `--ascii [COLS]` | off | print an ASCII biome preview (96 columns if no value) |
| `--out FILE` | `world.html` | output map |

Generation time grows with the cell count: about 6 s at 256x128 and about 25 s at
512x256 on a laptop.

## Viewing in a browser

```
python3 -m http.server 8000
```

then open <http://localhost:8000/world.html>. The layer buttons switch between
**Biomes**, **Elevation** (hypsometric tints plus ocean depth), **Temperature**,
**Moisture** and **Plates**; the check boxes toggle the rivers-and-lakes overlay (river
width shading follows flow), hillshading and a 30-degree graticule. The legend updates
with the layer (biomes show their share of the planet's surface area), and hovering the
map shows latitude/longitude, elevation in metres, temperature, moisture, biome, water and
plate for that cell. The file is self-contained and also opens directly from disk.

## Library example

```python
from terraforge import generate_world
from terraforge.climate import BIOMES

world = generate_world(seed=7, width=128)
print(round(world.ocean_fraction(), 3))          # 0.62
areas = world.biome_areas()
top = max(range(len(BIOMES)), key=lambda k: areas[k] if k > 2 else 0)
print("most common land biome:", BIOMES[top][0])
k = world.width * (world.height // 2) + 10       # a cell on the equator
print(world.temperature[k], world.moisture[k], world.downstream[k])
```

## Tests

```
$ python3 -m unittest discover -s tests -v
...
Ran 26 tests in 3.590s

OK
```

Covered: noise determinism, bounds and seamless east-west wrap; plate determinism and
continental crust height; world determinism; elevation in [0, 1]; ocean fraction near the
target; biome totals equal the cell count and areas sum to 1; downstream accumulation is
monotonic, every land cell drains to the sea, and rainfall is conserved at the outlets;
rivers only on land above threshold; temperature decreases with latitude (formula and
generated world) and with altitude; wind bands, a windward/lee rain-shadow check and the
Whittaker table; pit filling on a hand-built grid; viewer encoding and the CLI.

## Roadmap

* Erosion: stream-power incision and thermal weathering iterations on the height field.
* Seasonal climate (axial tilt) with monthly temperature/precipitation and Koppen classes.
* Ocean currents influencing coastal temperature.
* Orthographic globe view with drag-to-rotate in the viewer.
* Region naming and settlement placement for a fantasy-map mode.

## License

MIT; see [LICENSE](LICENSE).
