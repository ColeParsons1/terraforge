"""Monthly precipitation and Koppen-Geiger climate classes.

Annual precipitation (mm) comes from the moisture index; its monthly share
follows the latitude circulation belts, which shift with the sub-solar
latitude, so the tropics get a wet season when the sun is overhead and the
subtropical dry belt creeps poleward in summer (Mediterranean dry summers).
Classification follows Kottek et al. (2006).
"""

import math

from .seasons import EARTH_TILT, declination, monthly_temperature_at

__all__ = ["KOPPEN", "annual_precip_mm", "monthly_precip_shares", "classify",
           "koppen_grid"]

# (code, colour) -- index 0 is the ocean; colours follow the usual Koppen map
KOPPEN = (
    ("ocean", "#1b3a5c"),
    ("Af", "#0000fe"), ("Am", "#0077ff"), ("Aw", "#46a9fa"),
    ("BWh", "#fe0000"), ("BWk", "#fe9695"), ("BSh", "#f5a301"), ("BSk", "#ffdb63"),
    ("Csa", "#ffff00"), ("Csb", "#c6c700"), ("Csc", "#969600"),
    ("Cwa", "#96ff96"), ("Cwb", "#63c764"), ("Cwc", "#329633"),
    ("Cfa", "#c6ff4e"), ("Cfb", "#66ff33"), ("Cfc", "#33c701"),
    ("Dsa", "#ff00fe"), ("Dsb", "#c600c7"), ("Dsc", "#963295"), ("Dsd", "#966495"),
    ("Dwa", "#abb1ff"), ("Dwb", "#5a77db"), ("Dwc", "#4c51b5"), ("Dwd", "#320087"),
    ("Dfa", "#00ffff"), ("Dfb", "#38c7ff"), ("Dfc", "#007e7d"), ("Dfd", "#00455e"),
    ("ET", "#b2b2b2"), ("EF", "#686868"),
)
_ID = dict((code, k) for k, (code, _) in enumerate(KOPPEN))


def annual_precip_mm(moisture):
    """Annual precipitation (mm) for a moisture index in [0, 1]."""
    return 2600.0 * moisture * moisture


def _belt(lat):
    # wet equator, dry 30 deg, wet 60 deg, dry poles -- as in climate.moisture_grid
    return 0.5 + 0.5 * math.cos(6.0 * lat)


def monthly_precip_shares(lat, tilt=EARTH_TILT):
    """Twelve non-negative monthly weights averaging exactly 1."""
    raw = [0.15 + _belt(lat - 0.5 * declination(m, tilt)) for m in range(12)]
    mean = sum(raw) / 12.0
    return [r / mean for r in raw]


def classify(temps, precip, lat):
    """Koppen code for 12 monthly temperatures (deg C) and precipitation
    totals (mm), January first, at latitude ``lat`` (radians)."""
    t_max, t_min = max(temps), min(temps)
    t_ann = sum(temps) / 12.0
    p_ann = sum(precip)
    if t_max < 10.0:
        return "ET" if t_max > 0.0 else "EF"
    summer = range(3, 9) if lat >= 0 else (9, 10, 11, 0, 1, 2)
    winter = [m for m in range(12) if m not in summer]
    p_sum = sum(precip[m] for m in summer)
    if p_sum >= 0.7 * p_ann:
        p_th = 2.0 * t_ann + 28.0
    elif p_sum <= 0.3 * p_ann:
        p_th = 2.0 * t_ann
    else:
        p_th = 2.0 * t_ann + 14.0
    if p_ann < 10.0 * p_th:
        kind = "W" if p_ann < 5.0 * p_th else "S"
        return "B" + kind + ("h" if t_ann >= 18.0 else "k")
    p_min = min(precip)
    if t_min >= 18.0:
        if p_min >= 60.0:
            return "Af"
        return "Am" if p_min >= 100.0 - p_ann / 25.0 else "Aw"
    group = "C" if t_min > -3.0 else "D"
    ps_min = min(precip[m] for m in summer)
    ps_max = max(precip[m] for m in summer)
    pw_min = min(precip[m] for m in winter)
    pw_max = max(precip[m] for m in winter)
    if ps_min < 40.0 and ps_min < pw_max / 3.0:
        second = "s"
    elif pw_min < ps_max / 10.0:
        second = "w"
    else:
        second = "f"
    warm_months = sum(1 for t in temps if t >= 10.0)
    if t_max >= 22.0:
        third = "a"
    elif warm_months >= 4:
        third = "b"
    elif group == "D" and t_min < -38.0:
        third = "d"
    else:
        third = "c"
    return group + second + third


def koppen_grid(elev, moisture, ocean, sea_level, width, height, lats, tilt=EARTH_TILT):
    """Koppen class id (index into ``KOPPEN``) for every cell; 0 for ocean."""
    out = []
    shares_by_row = [monthly_precip_shares(lat, tilt) for lat in lats]
    for k in range(width * height):
        if ocean[k]:
            out.append(0)
            continue
        lat = lats[k // width]
        temps = [monthly_temperature_at(lat, elev[k], sea_level, m, tilt) for m in range(12)]
        p_month = annual_precip_mm(moisture[k]) / 12.0
        precip = [p_month * s for s in shares_by_row[k // width]]
        out.append(_ID[classify(temps, precip, lat)])
    return out
