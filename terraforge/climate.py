"""Climate: temperature from latitude and altitude, moisture from prevailing
winds, and Whittaker-style biome classification."""

import math

__all__ = ["sea_level_temperature", "temperature_at", "temperature_grid", "wind_direction",
           "wind_precipitation", "moisture_grid", "BIOMES", "biome_index", "classify_biomes"]

LAPSE = 42.0  # degrees C lost between sea level and the highest summit


def sea_level_temperature(lat):
    """Mean annual sea-level temperature (deg C) at latitude ``lat`` (radians)."""
    return -22.0 + 52.0 * math.cos(lat)


def temperature_at(lat, elevation, sea_level):
    """Temperature at a given latitude and normalised elevation in [0, 1].

    Land above sea level cools linearly with height (lapse rate); the
    ocean surface uses the sea-level value.
    """
    t = sea_level_temperature(lat)
    if elevation > sea_level and sea_level < 1.0:
        t -= LAPSE * (elevation - sea_level) / (1.0 - sea_level)
    return t


def temperature_grid(elev, sea_level, width, height, lats):
    return [temperature_at(lats[k // width], elev[k], sea_level) for k in range(width * height)]


def wind_direction(lat):
    """East-west component of the prevailing surface wind: +1 blows toward
    the east (westerlies, 30-60 deg), -1 toward the west (trade winds and
    polar easterlies)."""
    a = abs(math.degrees(lat))
    return 1 if 30.0 <= a < 60.0 else -1


def _blur(values, width, height, passes):
    v = list(values)
    for _ in range(passes):
        out = [0.0] * len(v)
        for y in range(height):
            y0, y1 = max(0, y - 1), min(height - 1, y + 1)
            for x in range(width):
                xl, xr = (x - 1) % width, (x + 1) % width
                s = 0.0
                for yy in (y0, y, y1):
                    r = yy * width
                    s += v[r + xl] + v[r + x] + v[r + xr]
                out[y * width + x] = s / 9.0
        v = out
    return v


def _warmth(t):
    """How much humidity air can take up over water at temperature ``t``
    (deg C): 0.25 over frozen seas up to 1.0 over warm tropical water."""
    return min(1.0, max(0.25, (t + 15.0) / 40.0))


def wind_precipitation(elev, ocean, sea_level, width, height, lats, temps=None):
    """Raw (unblurred) rainfall from the prevailing-wind sweep of each row.

    Air starts over the first ocean cell of the row holding as much humidity
    as that water's temperature allows, recharges over every ocean cell it
    crosses toward that cell's own warmth, and rains out over land, faster
    on rising ground.
    """
    n = width * height
    precip = [0.0] * n
    relief = 1.0 - sea_level if sea_level < 1.0 else 1.0
    for y in range(height):
        row = y * width
        dx = wind_direction(lats[y])
        start = None
        for x in range(width):
            if ocean[row + x]:
                start = x
                break
        x = start if start is not None else 0
        if start is None:
            h = 0.35
        else:
            h = 1.0 if temps is None else _warmth(temps[row + x])
        prev = elev[row + x]
        for _ in range(width + 1):
            k = row + x
            e = elev[k]
            if ocean[k]:
                warmth = 1.0 if temps is None else _warmth(temps[k])
                if warmth > h:
                    h += 0.22 * (warmth - h)
                precip[k] = 0.5 * h
            else:
                rise = max(0.0, (e - prev) / relief)
                frac = min(0.85, 0.035 + 9.0 * rise)
                rain = h * frac
                h -= rain * 0.9           # a little re-evaporates from the ground
                precip[k] = rain
            prev = e
            x = (x + dx) % width
    return precip


def moisture_grid(elev, ocean, sea_level, width, height, lats, temps=None):
    """Moisture index in [0, 1] for every cell.

    Air picks up humidity over the ocean and is swept along each row by the
    prevailing wind.  Over land it rains out gradually, and much faster on
    rising (windward) slopes, which leaves rain shadows in the lee of
    mountain ranges.  The result is blended with the latitude circulation
    pattern (wet equator, dry 30 deg belts, wet 60 deg, dry poles).
    """
    n = width * height
    precip = wind_precipitation(elev, ocean, sea_level, width, height, lats, temps)
    precip = _blur(precip, width, height, 2)
    land = sorted(p for p, o in zip(precip, ocean) if not o)
    ref = land[int(0.9 * (len(land) - 1))] if land else 1.0
    ref = ref or 1.0
    out = []
    for k in range(n):
        lat = lats[k // width]
        m_lat = 0.5 + 0.5 * math.cos(6.0 * lat) * (0.6 + 0.4 * math.cos(lat))
        m = 0.6 * min(1.0, precip[k] / ref) + 0.4 * m_lat
        out.append(1.0 if ocean[k] else max(0.0, min(1.0, m)))
    return out


# (name, colour) -- index order is the biome id stored in the world
BIOMES = (
    ("deep ocean", "#123a6b"),
    ("shallow sea", "#2a6bb0"),
    ("sea ice", "#dfe9f2"),
    ("ice sheet", "#f4f8fb"),
    ("tundra", "#a9b7a2"),
    ("boreal forest", "#3f6b4d"),
    ("cold desert", "#c4b991"),
    ("temperate grassland", "#a9c26a"),
    ("temperate forest", "#4f9a46"),
    ("temperate rainforest", "#2f7d5d"),
    ("hot desert", "#e3c47c"),
    ("savanna", "#c7b04e"),
    ("tropical seasonal forest", "#6aa53a"),
    ("tropical rainforest", "#1f7a32"),
    ("alpine", "#8c8478"),
)

_NAME_TO_ID = dict((name, k) for k, (name, _) in enumerate(BIOMES))


def biome_index(temperature, moisture, elevation, sea_level):
    """Whittaker-style lookup on temperature (deg C) and moisture (0..1)."""
    B = _NAME_TO_ID
    if elevation <= sea_level:
        if temperature < -12.0:
            return B["sea ice"]
        return B["deep ocean"] if elevation < sea_level - 0.07 else B["shallow sea"]
    rel = (elevation - sea_level) / (1.0 - sea_level) if sea_level < 1.0 else 0.0
    if temperature < -10.0:
        return B["ice sheet"]
    if rel > 0.68:
        return B["alpine"]
    if temperature < 0.0:
        return B["tundra"]
    if temperature < 8.0:
        return B["cold desert"] if moisture < 0.22 else B["boreal forest"]
    if temperature < 20.0:
        if moisture < 0.2:
            return B["cold desert"]
        if moisture < 0.4:
            return B["temperate grassland"]
        if moisture < 0.72:
            return B["temperate forest"]
        return B["temperate rainforest"]
    if moisture < 0.22:
        return B["hot desert"]
    if moisture < 0.45:
        return B["savanna"]
    if moisture < 0.7:
        return B["tropical seasonal forest"]
    return B["tropical rainforest"]


def classify_biomes(temps, moist, elev, sea_level):
    return [biome_index(t, m, e, sea_level) for t, m, e in zip(temps, moist, elev)]
