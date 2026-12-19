"""Height-field erosion: stream-power fluvial incision.

Incision follows the stream-power law ``dh/dt = -K * A**m * S`` (A = upstream
rainfall, S = slope to the receiver), solved implicitly cell by cell from the
outlets upward (Braun & Willett 2013), which is stable for any step size and
never makes a cell lower than its receiver.  Only land changes: ocean cells
are left alone and land is never cut below sea level, so the ocean mask and
ocean fraction are unchanged.
"""

from . import hydrology

__all__ = ["stream_power_incision"]

SEA_MARGIN = 1e-6


def stream_power_incision(elev, width, height, ocean, rain, sea_level, steps=10, k=0.01, m=0.5):
    """Return a new elevation list after ``steps`` incision iterations.

    ``k`` scales the erodibility; drainage area is the accumulated
    ``rain`` normalised by the mean land rainfall, so ``k`` does not depend
    on the map size.
    """
    if steps < 0:
        raise ValueError("erosion steps must be >= 0")
    h = list(elev)
    land_rain = [r for r, o in zip(rain, ocean) if not o]
    mean_rain = (sum(land_rain) / len(land_rain)) if land_rain else 1.0
    mean_rain = mean_rain or 1.0
    floor = sea_level + SEA_MARGIN
    n = width * height
    for _ in range(steps):
        filled = hydrology.fill_depressions(h, width, height, ocean)
        down = hydrology.flow_directions(filled, width, height, ocean)
        acc = hydrology.flow_accumulation(filled, down, rain)
        new = list(filled)
        # receivers before donors: ascending filled height
        for i in sorted(range(n), key=filled.__getitem__):
            d = down[i]
            if d < 0 or ocean[i]:
                continue
            dist = 1.0
            if i % width != d % width and i // width != d // width:
                dist = 2 ** 0.5
            f = k * (acc[i] / mean_rain) ** m / dist
            hi = (filled[i] + f * new[d]) / (1.0 + f)
            new[i] = hi
        for i in range(n):
            if ocean[i]:
                continue
            # depressions (filled above the ground) keep their floor
            if new[i] < h[i]:
                h[i] = max(new[i], floor)
    return h
