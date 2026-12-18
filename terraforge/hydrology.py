"""Hydrology: depression filling, D8 downhill flow, accumulation, rivers, lakes.

The map is an equirectangular grid: it wraps east-west and is closed at the
poles.
"""

import heapq

__all__ = ["neighbors", "fill_depressions", "flow_directions", "flow_accumulation",
           "river_mask", "lake_mask", "Hydrology", "compute_hydrology"]

_OFFS = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))
_DIAG = 2 ** 0.5


def neighbors(i, width, height):
    """Yield ``(index, distance)`` of the 8 neighbours of cell ``i``."""
    x, y = i % width, i // width
    for dx, dy in _OFFS:
        ny = y + dy
        if ny < 0 or ny >= height:
            continue
        yield ny * width + (x + dx) % width, (_DIAG if dx and dy else 1.0)


def fill_depressions(elev, width, height, ocean, eps=1e-7):
    """Priority-flood (Barnes et al.) with an epsilon gradient.

    Every land cell ends up with a strictly lower neighbour, so water can
    always drain to the sea.  Ocean cells are the outlets; if the planet has
    no ocean, the lowest cell becomes the single outlet.
    """
    n = width * height
    filled = list(elev)
    done = bytearray(n)
    heap = []
    for i in range(n):
        if ocean[i]:
            done[i] = 1
            heap.append((elev[i], i))
    if not heap:
        lo = min(range(n), key=lambda k: elev[k])
        done[lo] = 1
        heap.append((elev[lo], lo))
    heapq.heapify(heap)
    push, pop = heapq.heappush, heapq.heappop
    while heap:
        v, i = pop(heap)
        for j, _ in neighbors(i, width, height):
            if done[j]:
                continue
            done[j] = 1
            fj = elev[j]
            if fj <= v + eps:
                fj = v + eps
            filled[j] = fj
            push(heap, (fj, j))
    return filled


def flow_directions(filled, width, height, ocean):
    """Steepest-descent (D8) receiver of each cell; -1 for ocean outlets."""
    n = width * height
    down = [-1] * n
    for i in range(n):
        if ocean[i]:
            continue
        hi = filled[i]
        best, best_slope = -1, 0.0
        for j, d in neighbors(i, width, height):
            drop = hi - filled[j]
            if drop > 0:
                slope = drop / d
                if slope > best_slope:
                    best, best_slope = j, slope
        down[i] = best
    return down


def flow_accumulation(filled, down, rain):
    """Upstream-summed rainfall: ``acc[i] = rain[i] + sum(acc[upstream])``.

    Cells are visited from high to low, so each cell's total is complete
    before it is passed downstream.
    """
    acc = list(rain)
    for i in sorted(range(len(filled)), key=filled.__getitem__, reverse=True):
        d = down[i]
        if d >= 0:
            acc[d] += acc[i]
    return acc


def river_mask(acc, ocean, threshold):
    return [bool(not o and a >= threshold) for a, o in zip(acc, ocean)]


def lake_mask(elev, filled, ocean, min_depth=0.012):
    return [bool(not o and f - e >= min_depth) for e, f, o in zip(elev, filled, ocean)]


class Hydrology(object):
    def __init__(self, filled, down, accumulation, river, lake, threshold):
        self.filled = filled
        self.down = down
        self.accumulation = accumulation
        self.river = river
        self.lake = lake
        self.threshold = threshold


def compute_hydrology(elev, width, height, ocean, rain, river_cells=None, frozen=None):
    """Run the full pipeline.  ``river_cells`` sets how many cells' worth of
    average land rainfall a catchment needs before it is drawn as a river.
    Cells flagged in ``frozen`` (ice sheets) still route flow but are never
    drawn as open rivers or lakes."""
    filled = fill_depressions(elev, width, height, ocean)
    down = flow_directions(filled, width, height, ocean)
    acc = flow_accumulation(filled, down, rain)
    land_rain = [r for r, o in zip(rain, ocean) if not o]
    mean_rain = (sum(land_rain) / len(land_rain)) if land_rain else 1.0
    if river_cells is None:
        river_cells = max(8, (width * height) // 1100)
    threshold = river_cells * mean_rain
    blocked = ocean if frozen is None else [o or f for o, f in zip(ocean, frozen)]
    return Hydrology(filled, down, acc, river_mask(acc, blocked, threshold),
                     lake_mask(elev, filled, blocked), threshold)
