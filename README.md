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
4. **Seasons and Koppen climates.** Axial tilt gives every cell twelve monthly
   temperatures (larger swings over land and toward the poles, opposite between the
   hemispheres) and monthly rainfall that follows the sun-shifted circulation belts;
   land is then classified into Koppen-Geiger climates (Af ... EF).
5. **Biomes.** A Whittaker-style lookup on temperature and moisture assigns one of 15
   biomes (oceans, sea ice, ice sheet, tundra, boreal forest, deserts, grassland, forests,
   savanna, rainforests, alpine).

The committed [`world.html`](world.html) is seed 42 at 256x128.

## The hard system

The core engine is the **coupled terrain simulation** — the pipeline in
`terraforge/world.py` where elevation (fractal Perlin noise + tectonic
plate uplift) drives hydrology (depression filling, D8 flow directions,
flow accumulation, rivers and lakes) which drives climate (latitude +
lapse-rate temperature, wind-band moisture) which drives biome
classification.

The hard problem it must get right: **physical consistency of the
coupling.** A procedurally coloured grid is easy; what is hard is that
the layers must obey their physics *after* being composed:

- **Rivers only flow downhill** — after priority-flood depression
  filling, every land cell has a strictly-downstream path, flow
  accumulation is monotonically non-decreasing downstream, and every land
  cell drains to the sea (test-verified, including a hand-built pit).
- **Climate responds to latitude and elevation** — temperature strictly
  decreases with latitude and with altitude (lapse rate), and the
  wind-band moisture sweep produces orographic rain shadows (a windward/lee
  check is in the suite).
- **Every cell classified exactly once** — biome totals equal the cell
  count and biome areas sum to 1, so nothing is dropped or double-counted
  by the Whittaker lookup.
- **Determinism** — the same seed regenerates the same world (and the
  committed `world.html` byte-identically; verified 2026-12-18).

**How it is scored** — the test suite:

```
$ python3 -m unittest discover -s tests
...
Ran 80 tests in 8.863s

OK
```

80 tests, all passing (measured 2026-12-18, Python 3.9). Each guarantee
above maps to named tests: `test_downstream_accumulation_monotonic`,
`test_every_land_cell_drains_to_the_sea`, `test_rainfall_is_conserved_at_outlets`,
`test_temperature_decreases_with_latitude` (both the formula and a full
generated world), `test_altitude_cools`, `test_rain_shadow`,
`test_biome_totals`, `test_elevation_in_unit_interval`,
`test_ocean_fraction_close_to_target`, `test_seeded_determinism`, and the
`check_world` sweep tests in `tests/test_verify.py` (also run on eroded worlds).

**Scale (measured, 2026-12-18, this machine):** 256x128 = 32,768 cells
generated in **4.6 s**; 384x192 = 73,728 cells in **9.6 s**; 512x256 =
131,072 cells in **19.4 s**. The committed `world.html` regenerates
byte-identically from `python3 -m terraforge generate --seed 42 --size
256`. The bar is that the physical-consistency guarantees hold at every
size; `python3 -m terraforge verify` measures that with a multi-seed sweep
(72 worlds — seeds 1-24 at widths 48, 96 and 128 — all passed every check in
61 s on 2026-12-18).

## Features implemented

| Module | Contents |
| --- | --- |
| `terraforge/noise.py` | Seeded improved Perlin noise in 3-D, fBm, sphere sampling helpers |
| `terraforge/tectonics.py` | Plates (continental/oceanic, Euler-pole rotation), warped spherical Voronoi, convergence-driven boundary uplift, softened crust steps |
| `terraforge/hydrology.py` | Priority-flood depression filling, D8 flow directions, flow accumulation, river and lake masks (east-west wrap, closed poles) |
| `terraforge/climate.py` | Latitude + lapse-rate temperature, wind-band moisture sweep with orographic rain shadows, Whittaker biome table and colours |
| `terraforge/erosion.py` | Implicit stream-power fluvial incision and mass-conserving thermal weathering on the land (ocean and sea level untouched) |
| `terraforge/seasons.py` | Monthly temperatures from axial tilt: hemispheric, continental, still monotonic in latitude and altitude every month |
| `terraforge/koppen.py` | Monthly precipitation following the sun-shifted circulation belts, Koppen-Geiger classification (Kottek et al.) |
| `terraforge/settlements.py` | Habitability score (biome, fresh water, coast, flatness) and greedy, great-circle-spaced settlement placement |
| `terraforge/world.py` | `generate_world()` pipeline and the `World` object (area-weighted ocean fraction and biome areas, summary) |
| `terraforge/export.py` | Dependency-free PNG writer (zlib), per-layer colouring matching the viewer, 16-bit PGM heightmap |
| `terraforge/viewer.py` | `world.html`: one byte per cell per layer (base64), toggleable layers, overlays, legend, hover readout |
| `terraforge/verify.py` | `check_world()` physical-consistency checks and a multi-seed `sweep()` |
| `terraforge/cli.py` | `generate` command with stats table and optional ASCII preview; `verify` sweep |

## Requirements

* Python 3.9+ (tested with 3.9.6), standard library only.
* A modern browser for `world.html`.

## Usage

From the repository root:

```
$ python3 -m terraforge generate --seed 42 --size 256 --out world.html --ascii 64
terraforge: seed 42, 256x128 cells, generated in 4.3s
plates: 14 (6 continental)   ocean: 62.0%   sea level: 0.372
rivers: 687 cells   lakes: 448 cells   land temperature: -32.1 .. 29.9 C
biomes (area-weighted share of the surface):
    biome                      cells    area
  . deep ocean                 17183   59.2%
  % cold desert                 2000    8.2%
  # ice sheet                   4938    5.2%
  " temperate grassland          981    4.4%
  , tundra                      1562    4.1%
  ^ boreal forest               1019    3.5%
  @ tropical rainforest          746    3.5%
  ' temperate forest             766    3.4%
  - shallow sea                  646    2.0%
  & tropical seasonal forest     362    1.7%
  + savanna                      301    1.4%
  ; temperate rainforest         288    1.2%
  A alpine                       224    1.0%
  : sea ice                     1700    0.8%
  * hot desert                    52    0.2%
koppen climates (share of land, axial tilt 23.4 deg): ET 26%  BWk 18%  Af 7%  Cfb 7%  BSk 6%  Aw 5%  EF 5%  BWh 5%
::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::
#####################-.......................................--#
################,,,-...........................................,
,,,,,,,,,,,,,~,,,^-.............................................
..^^%%~^~%^%,%%^%%;.............................................
....'%~%"~%%%%%%,%'.............................................
....+"~%%%%,AA%"%'@................"'-..........................
.....&""~"AA"'&~&@.......--..---'&++++'@@@......................
.....'""AA^''@@-....&""""""~;@"'+~&+'&&@@@@@....................
.....^AA^;@..........""~""^^""""""++""'~&&@+@@..................
......................"%%%%%%%%%%%%%~%%%%%%+%%''................
.........................'^%%%%~%~~%%""%%%%"%%%%&...............
.........................^^^%%%^^%%~^^^%%'"''~'~%-..............
...-.....................^,,,,,,,~,,,,,,,,~,,,,^,,^.............
--......................,#####################~~#~#~~##,.....---
##::::::::::::::::::::##########################################
wrote world.html (316.3 KB)
```

(`~` in the ASCII preview marks rivers and lakes.)

Options:

| Flag | Default | Meaning |
| --- | --- | --- |
| `--seed N` | 42 | world seed (fully deterministic) |
| `--size N` | 256 | map width in cells; height is half of it |
| `--ocean F` | 0.62 | fraction of the surface area under water |
| `--plates N` | 14 | number of tectonic plates |
| `--tilt DEG` | 23.44 | axial tilt driving the seasons behind the Koppen classes (0-60) |
| `--erosion STEPS` | 0 | stream-power erosion iterations that carve river valleys |
| `--weathering STEPS` | 0 | thermal weathering passes that slump over-steep slopes |
| `--settlements N` | 0 | place and list the N best settlement sites |
| `--ascii [COLS]` | off | print an ASCII biome preview (96 columns if no value) |
| `--out FILE` | `world.html` | output map (`--out ""` skips it) |
| `--png FILE` | off | also write a PNG image of one layer |
| `--json FILE` | off | also write a JSON report: parameters, summary, biome and Koppen area shares |
| `--heightmap FILE` | off | also write a 16-bit binary PGM of the elevation |
| `--layer NAME` | `biome` | PNG layer: biome, koppen, elevation, temperature, moisture or plate |
| `--scale N` | 2 | PNG pixels per cell (1-16) |

`--png` writes a plain image of one layer (rivers and lakes drawn on top) with no
third-party imaging library:

```
$ python3 -m terraforge generate --seed 42 --size 256 --out "" --png koppen.png --layer koppen
...
wrote koppen.png (koppen layer, 512x256 px, 33.5 KB)
```

`--settlements N` scores every land cell for habitability (biome, fresh water from a
river or lake, coast access, flat ground) and picks the best sites greedily with a
minimum great-circle spacing, so they spread over the continents:

```
$ python3 -m terraforge generate --seed 42 --size 256 --out "" --settlements 8
...
settlements (best sites, spread over the land):
    #   lat     lon    score  water        biome
    1   27.4S   64.0E   1.28  river        temperate grassland
    2   34.5N  147.0W   1.26  river        temperate grassland
    3   10.5S   31.6E   1.25  river        temperate grassland
    4   41.5S    4.9E   1.25  river        temperate grassland
    5    9.1N  142.7W   1.23  river        temperate grassland
    6   13.4S   55.5W   1.23  river        temperate grassland
    7   17.6S   23.2W   1.22  river        temperate grassland
    8    3.5N  111.8W   1.21  river        temperate forest
```

`--json` saves a machine-readable report of the world: the generation parameters
(seed, size, target ocean fraction, plates, tilt, erosion and weathering steps), the
summary shown above, and the cells and area share of every biome and Koppen class.

`--heightmap` writes the elevation as a 16-bit binary PGM (P5, maxval 65535, one pixel
per cell), which GIMP, Blender and most terrain tools open directly; the header comment
records the seed and the sea level on the same 0-1 scale:

```
$ python3 -m terraforge generate --seed 42 --size 256 --out "" --heightmap heightmap.pgm
...
wrote heightmap.pgm (16-bit heightmap, 64.1 KB)
```

`--erosion` runs implicit stream-power incision (`dh = -K A^0.5 S`, solved from the
outlets upward so a cell never drops below its receiver) on the land before climate and
hydrology are computed. Big rivers cut the deepest valleys; many filled pits are drained,
so lakes shrink:

```
$ python3 -m terraforge generate --seed 42 --size 256 --erosion 10 --out eroded.html
terraforge: seed 42, 256x128 cells, generated in 11.1s
plates: 14 (6 continental)   ocean: 62.0%   sea level: 0.372
rivers: 684 cells   lakes: 275 cells   land temperature: -32.1 .. 30.0 C
...
```

`--weathering` then lets land steeper than a talus step (0.03 per cell at width 256,
scaled for other widths) slide half the excess to its steepest land neighbour each pass.
Material only moves between land cells, so total land height is conserved and the
coastline does not move:

```
$ python3 -m terraforge generate --seed 42 --size 256 --erosion 10 --weathering 5 --out eroded.html
terraforge: seed 42, 256x128 cells, generated in 12.1s
plates: 14 (6 continental)   ocean: 62.0%   sea level: 0.372
rivers: 638 cells   lakes: 299 cells   land temperature: -32.1 .. 30.0 C
...
```

Generation time grows with the cell count (measured 2026-12-18): 4.6 s at 256x128,
9.6 s at 384x192 and 19.4 s at 512x256.

## Verifying the physics across many worlds

`verify` generates a world for every seed and size and runs every guarantee
from "The hard system" on it: elevation in [0, 1], strictly downhill flow
with monotonic accumulation, every land cell reaching the sea, rainfall
conserved at the outlets, sea temperature falling poleward, one biome per
cell agreeing with the ocean mask, rivers only on land above the threshold,
and the ocean fraction on target. It exits with status 1 and lists the
violations if any world fails.

```
$ python3 -m terraforge verify --seeds 1-24 --sizes 48,96,128
terraforge verify: 24 seeds x 3 sizes, 8 checks per world
72/72 worlds passed every check in 61.1s
```

`--seeds` takes ranges and lists (`1-8`, `3,7,11-14`), `--sizes` a
comma-separated list of widths, `-v` prints one line per world, and
`--ocean`/`--plates`/`--erosion`/`--weathering` are passed to every world, so
eroded terrain is swept too:

```
$ python3 -m terraforge verify --seeds 1-12 --sizes 64,128 --erosion 8 --weathering 4
terraforge verify: 12 seeds x 2 sizes, 8 checks per world
24/24 worlds passed every check in 25.4s
```

## Viewing in a browser

```
python3 -m http.server 8000
```

then open <http://localhost:8000/world.html>. The layer buttons switch between
**Biomes**, **Elevation** (hypsometric tints plus ocean depth), **Temperature**,
**Moisture**, **Koppen** (climate classes, legend shows each class's share of the land)
and **Plates**; the check boxes toggle the rivers-and-lakes overlay (river
width shading follows flow), hillshading, a 30-degree graticule and the 12 best settlement sites (numbered by rank).
A side panel shows the current layer on an orthographic, sun-shaded globe that rotates as
you drag it. The legend updates
with the layer (biomes show their share of the planet's surface area), and hovering the
map shows latitude/longitude, elevation in metres, temperature, moisture, biome, Koppen
class, water and plate for that cell. The file is self-contained and also opens directly from disk.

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
Ran 80 tests in 8.863s

OK
```

Covered: noise determinism, bounds and seamless east-west wrap; plate determinism and
continental crust height; world determinism; elevation in [0, 1]; ocean fraction near the
target; biome totals equal the cell count and areas sum to 1; downstream accumulation is
monotonic, every land cell drains to the sea, and rainfall is conserved at the outlets;
rivers only on land above threshold; temperature decreases with latitude (formula and
generated world) and with altitude; wind bands, a windward/lee rain-shadow check and the
Whittaker table; pit filling on a hand-built grid; viewer encoding and the CLI. Also:
per-cell sea recharge in the moisture sweep; the `verify` checks catching tampered worlds;
stream-power incision and thermal weathering invariants (sea untouched, land only lowered
or mass-conserving, guarantees kept); monthly temperatures averaging to the annual model
and staying monotonic each month; Koppen rules on hand-made climates; PNG, PGM and JSON
exports; settlement scoring and spacing; input validation for every CLI option.

## Roadmap

Most future milestones deepen the physical consistency of the coupling:

* **Erosion**: sediment deposition in basins and deltas, to balance the
  incision and weathering already implemented.
* **Seasonal climate**: let the monthly temperatures drive seasonal sea ice
  and snow cover, and feed seasonal rainfall into river discharge.
* Ocean currents influencing coastal temperature, with a
  coastal-temperature gradient check.
* Region naming and roads between settlements for a fantasy-map mode.

## License

MIT; see [LICENSE](LICENSE).
