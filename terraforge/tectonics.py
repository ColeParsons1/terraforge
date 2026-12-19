"""Toy plate tectonics on the sphere.

Plates are spherical Voronoi cells around random seed points (with noisy,
warped boundaries).  Each plate is continental or oceanic and rotates about
its own Euler pole.  Where two plates converge the crust is pushed up
(mountain ranges, island arcs); where they diverge it sags into rifts and
mid-ocean ridges are modest.
"""

import math
import random

from .noise import Perlin3, sphere_point

__all__ = ["Plate", "PlateField", "generate_plates", "MAX_PLATES"]

# plate ids are stored one byte per cell in world.html
MAX_PLATES = 255


def _norm(v):
    m = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return (v[0] / m, v[1] / m, v[2] / m)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


class Plate(object):
    __slots__ = ("index", "seed", "continental", "base", "omega")

    def __init__(self, index, seed, continental, base, omega):
        self.index = index
        self.seed = seed              # unit vector at the plate centre
        self.continental = continental
        self.base = base              # base crust height contribution
        self.omega = omega            # angular velocity vector (Euler pole * rate)

    def velocity(self, p):
        """Surface velocity at unit vector ``p``: omega x p."""
        return _cross(self.omega, p)


class PlateField(object):
    """Per-cell plate id, crust base height and boundary uplift."""

    def __init__(self, width, height, plates, plate_id, base, uplift):
        self.width = width
        self.height = height
        self.plates = plates
        self.plate_id = plate_id
        self.base = base
        self.uplift = uplift


def generate_plates(width, height, seed=0, n_plates=14, continental_fraction=0.42,
                    boundary_width=0.09, warp=0.18):
    if not 2 <= n_plates <= MAX_PLATES:
        raise ValueError("plate count must be between 2 and %d (got %d)" % (MAX_PLATES, n_plates))
    rng = random.Random(seed * 7919 + 1)
    plates = []
    n_cont = max(1, int(round(n_plates * continental_fraction)))
    for k in range(n_plates):
        continental = k < n_cont
        # continents nucleate away from the poles (|lat| < ~50 deg)
        z = rng.uniform(-0.75, 0.75) if continental else rng.uniform(-1.0, 1.0)
        t = rng.uniform(0.0, 2.0 * math.pi)
        r = math.sqrt(1.0 - z * z)
        s = (r * math.cos(t), r * math.sin(t), z)
        base = rng.uniform(0.22, 0.38) if continental else rng.uniform(-0.38, -0.22)
        axis = _norm((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))
        rate = rng.uniform(0.4, 1.0)
        plates.append(Plate(k, s, continental, base, (axis[0] * rate, axis[1] * rate, axis[2] * rate)))

    warp_noise = Perlin3(seed * 31 + 5)
    plate_id = []
    base = []
    uplift = []
    seeds = [p.seed for p in plates]
    for j in range(height):
        for i in range(width):
            x, y, z, _ = sphere_point(i, j, width, height)
            p = (x, y, z)
            # warp the lookup point so boundaries meander
            q = _norm((x + warp * warp_noise.fbm(2 * x + 11, 2 * y, 2 * z, 3),
                       y + warp * warp_noise.fbm(2 * x, 2 * y + 23, 2 * z, 3),
                       z + warp * warp_noise.fbm(2 * x, 2 * y, 2 * z + 37, 3)))
            best = second = -1
            bd = sd = -2.0
            for k, s in enumerate(seeds):
                d = q[0] * s[0] + q[1] * s[1] + q[2] * s[2]
                if d > bd:
                    second, sd = best, bd
                    best, bd = k, d
                elif d > sd:
                    second, sd = k, d
            a, b = plates[best], plates[second]
            # distance to the bisecting plane of the two nearest seeds
            diff = (a.seed[0] - b.seed[0], a.seed[1] - b.seed[1], a.seed[2] - b.seed[2])
            dist = (bd - sd) / (math.sqrt(_dot(diff, diff)) or 1.0)
            # boundary normal pointing from plate a toward plate b, in the tangent plane
            n = (-diff[0], -diff[1], -diff[2])
            dp = _dot(n, p)
            n = _norm((n[0] - dp * p[0], n[1] - dp * p[1], n[2] - dp * p[2]))
            va, vb = a.velocity(p), b.velocity(p)
            convergence = _dot((va[0] - vb[0], va[1] - vb[1], va[2] - vb[2]), n)
            falloff = math.exp(-(dist / boundary_width) ** 2)
            if convergence > 0:
                # continents crumple higher than ocean floor
                strength = 0.55 if (a.continental or b.continental) else 0.3
            else:
                strength = 0.18
            plate_id.append(best)
            # soften the crust step across the boundary
            mix = 0.5 + 0.5 * math.tanh(dist / 0.06)
            base.append(b.base + (a.base - b.base) * mix)
            uplift.append(strength * convergence * falloff)
    return PlateField(width, height, plates, plate_id, base, uplift)
