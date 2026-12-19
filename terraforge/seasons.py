"""Seasonal climate: monthly temperature driven by axial tilt.

The annual-mean model in ``climate`` is kept exactly: each month adds a
seasonal swing that is zero at the equator, grows toward the poles, is
larger over land than over the sea (continentality) and is opposite in the
two hemispheres.  The swing is shaped like ``1 - cos(lat)`` and capped below
the annual pole-to-equator contrast, so every month still cools strictly
with latitude, and the lapse rate still cools every month with altitude.
"""

import math

from . import climate

__all__ = ["EARTH_TILT", "MONTHS", "declination", "season_phase", "swing",
           "monthly_temperature_at", "monthly_temperature_grid"]

EARTH_TILT = 23.44
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

LAND_SWING = 30.0    # deg C half-range at the pole over land, Earth tilt
SEA_SWING = 12.0     # ... and over the ocean


def season_phase(month):
    """+1 at the northern summer peak (mid-July), -1 at mid-January, with
    the twelve monthly values summing to exactly zero."""
    return math.cos(2.0 * math.pi * (month - 6) / 12.0)


def declination(month, tilt=EARTH_TILT):
    """Sub-solar latitude (radians) for ``month`` (0 = January)."""
    return math.radians(tilt) * season_phase(month)


def swing(lat, ocean, tilt=EARTH_TILT):
    """Half-range of the seasonal temperature cycle at ``lat``."""
    base = SEA_SWING if ocean else LAND_SWING
    return base * (tilt / EARTH_TILT) * (1.0 - math.cos(lat))


def monthly_temperature_at(lat, elevation, sea_level, month, tilt=EARTH_TILT):
    """Mean temperature (deg C) of ``month`` (0 = January)."""
    t = climate.temperature_at(lat, elevation, sea_level)
    hemi = 1.0 if lat >= 0 else -1.0
    return t + hemi * swing(lat, elevation <= sea_level, tilt) * season_phase(month)


def monthly_temperature_grid(elev, sea_level, width, height, lats, tilt=EARTH_TILT):
    """List of 12 per-cell temperature grids, January first."""
    if not 0.0 <= tilt <= 60.0:
        raise ValueError("axial tilt must be between 0 and 60 degrees")
    out = []
    for month in range(12):
        out.append([monthly_temperature_at(lats[k // width], elev[k], sea_level, month, tilt)
                    for k in range(width * height)])
    return out
