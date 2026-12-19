"""Physical-consistency checks for a generated world, and a multi-seed sweep.

``check_world`` returns a list of human-readable violations (empty when the
world obeys every guarantee the README promises); ``sweep`` runs it across
many seeds and sizes.
"""

import re
import time

from .climate import BIOMES
from .world import generate_world

__all__ = ["CHECKS", "check_world", "sweep", "parse_seeds"]

OCEAN_BIOMES = (0, 1, 2)


def _elevation(w):
    bad = [k for k, e in enumerate(w.elevation) if not 0.0 <= e <= 1.0]
    if bad:
        yield "elevation outside [0, 1] at %d cells (first %d)" % (len(bad), bad[0])


def _ocean_fraction(w, target, tol=0.03):
    if target is not None and abs(w.ocean_fraction() - target) > tol:
        yield "ocean fraction %.3f is not within %.2f of %.2f" % (w.ocean_fraction(), tol, target)


def _downhill(w):
    for i, d in enumerate(w.downstream):
        if d < 0:
            if not w.ocean[i]:
                yield "land cell %d has no downstream neighbour" % i
            continue
        if w.ocean[i]:
            yield "ocean cell %d routes flow onward" % i
        elif not w.filled[d] < w.filled[i]:
            yield "cell %d flows uphill or flat into %d" % (i, d)
        elif w.accumulation[d] < w.accumulation[i] or (not w.ocean[d] and not w.accumulation[d] > w.accumulation[i]):
            yield "accumulation drops from cell %d to %d" % (i, d)


def _drains(w):
    reaches = bytearray(w.size)          # 1 = known to reach the sea
    for i in range(w.size):
        if w.ocean[i]:
            reaches[i] = 1
    for i in range(w.size):
        path, k = [], i
        while k >= 0 and not reaches[k] and len(path) <= w.size:
            path.append(k)
            k = w.downstream[k]
        if k < 0 or not reaches[k]:
            yield "land cell %d never reaches the sea" % i
            continue
        for p in path:
            reaches[p] = 1


def _rain_conserved(w, rel=1e-9):
    delivered = sum(w.accumulation[k] - w.rain[k] for k in range(w.size) if w.ocean[k])
    total = sum(w.rain)
    if abs(delivered - total) > rel * max(1.0, total):
        yield "rain delivered to the sea %.6f differs from rain fallen %.6f" % (delivered, total)


def _latitude_cooling(w):
    for half in (range(w.height // 2), range(w.height - 1, (w.height - 1) // 2, -1)):
        prev = None
        for j in reversed(list(half)):      # equator outwards
            vals = [w.temperature[j * w.width + i] for i in range(w.width) if w.ocean[j * w.width + i]]
            if not vals:
                continue
            t = sum(vals) / len(vals)
            if prev is not None and t >= prev:
                yield "sea temperature does not fall poleward at row %d" % j
            prev = t


def _biomes(w):
    counts = w.biome_counts()
    if sum(counts) != w.size:
        yield "biome counts sum to %d, not %d" % (sum(counts), w.size)
    if abs(sum(w.biome_areas()) - 1.0) > 1e-9:
        yield "biome areas sum to %.12f" % sum(w.biome_areas())
    for k, b in enumerate(w.biome):
        if not 0 <= b < len(BIOMES):
            yield "cell %d has unknown biome %r" % (k, b)
        elif (b in OCEAN_BIOMES) != bool(w.ocean[k]):
            yield "cell %d biome %s disagrees with the ocean mask" % (k, BIOMES[b][0])


def _rivers(w):
    for k in range(w.size):
        if w.river[k] and (w.ocean[k] or w.accumulation[k] < w.river_threshold):
            yield "river at cell %d is in the sea or below the threshold" % k


CHECKS = (
    ("elevation in [0, 1]", _elevation),
    ("rivers flow downhill, accumulation monotonic", _downhill),
    ("every land cell drains to the sea", _drains),
    ("rainfall conserved at outlets", _rain_conserved),
    ("sea temperature falls with latitude", _latitude_cooling),
    ("every cell classified exactly once", _biomes),
    ("rivers on land above threshold", _rivers),
)


def check_world(world, ocean_target=None, limit=5):
    """Run every check; return up to ``limit`` violations per check as
    ``"<check>: <detail>"`` strings."""
    problems = []
    for name, fn in CHECKS:
        for n, msg in enumerate(fn(world)):
            if n >= limit:
                break
            problems.append("%s: %s" % (name, msg))
    for msg in _ocean_fraction(world, ocean_target):
        problems.append("ocean fraction on target: %s" % msg)
    return problems


def parse_seeds(text):
    """``"1-4,9"`` -> ``[1, 2, 3, 4, 9]`` (negative seeds allowed)."""
    seeds = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^(-?\d+)(?:-(-?\d+))?$", part)
        if not m:
            raise ValueError("bad seed list entry %r" % part)
        lo = int(m.group(1))
        hi = int(m.group(2)) if m.group(2) is not None else lo
        if hi < lo:
            raise ValueError("bad seed range %r" % part)
        seeds.extend(range(lo, hi + 1))
    if not seeds:
        raise ValueError("no seeds given")
    return seeds


def sweep(seeds, sizes, ocean_fraction=0.62, n_plates=14, report=None, erosion_steps=0,
          weathering_steps=0):
    """Generate and check a world for every (seed, size).  ``report`` is
    called with ``(seed, size, seconds, problems)`` after each world.
    Returns the total number of violations."""
    failures = 0
    for size in sizes:
        for seed in seeds:
            t0 = time.time()
            w = generate_world(seed=seed, width=size, ocean_fraction=ocean_fraction, n_plates=n_plates,
                               erosion_steps=erosion_steps, weathering_steps=weathering_steps)
            problems = check_world(w, ocean_target=ocean_fraction)
            failures += len(problems)
            if report:
                report(seed, size, time.time() - t0, problems)
    return failures
