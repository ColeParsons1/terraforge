"""Seeded 3-D gradient (Perlin "improved") noise and fractal sums.

Sampling 3-D noise on the unit sphere gives seamless planet maps: the
equirectangular image wraps east-west with no seam and has no pole pinch.
"""

import math
import random

__all__ = ["Perlin3", "sphere_point", "fbm_sphere_grid"]

_GRAD = (
    (1, 1, 0), (-1, 1, 0), (1, -1, 0), (-1, -1, 0),
    (1, 0, 1), (-1, 0, 1), (1, 0, -1), (-1, 0, -1),
    (0, 1, 1), (0, -1, 1), (0, 1, -1), (0, -1, -1),
    (1, 1, 0), (-1, 1, 0), (0, -1, 1), (0, -1, -1),
)


class Perlin3(object):
    """Ken Perlin's improved noise with a seed-shuffled permutation table.

    ``noise(x, y, z)`` returns roughly ``[-1, 1]`` (exactly 0 at lattice points).
    """

    def __init__(self, seed=0):
        rng = random.Random(seed)
        p = list(range(256))
        rng.shuffle(p)
        self.perm = p + p
        self.seed = seed

    def noise(self, x, y, z):
        perm = self.perm
        fx, fy, fz = math.floor(x), math.floor(y), math.floor(z)
        X, Y, Z = int(fx) & 255, int(fy) & 255, int(fz) & 255
        x -= fx
        y -= fy
        z -= fz
        u = x * x * x * (x * (x * 6 - 15) + 10)
        v = y * y * y * (y * (y * 6 - 15) + 10)
        w = z * z * z * (z * (z * 6 - 15) + 10)
        A = perm[X] + Y
        AA = perm[A] + Z
        AB = perm[A + 1] + Z
        B = perm[X + 1] + Y
        BA = perm[B] + Z
        BB = perm[B + 1] + Z
        g = _GRAD

        def grad(h, x, y, z):
            gx, gy, gz = g[h & 15]
            return gx * x + gy * y + gz * z

        x1, y1, z1 = x - 1, y - 1, z - 1
        n000 = grad(perm[AA], x, y, z)
        n100 = grad(perm[BA], x1, y, z)
        n010 = grad(perm[AB], x, y1, z)
        n110 = grad(perm[BB], x1, y1, z)
        n001 = grad(perm[AA + 1], x, y, z1)
        n101 = grad(perm[BA + 1], x1, y, z1)
        n011 = grad(perm[AB + 1], x, y1, z1)
        n111 = grad(perm[BB + 1], x1, y1, z1)
        a = n000 + u * (n100 - n000)
        b = n010 + u * (n110 - n010)
        c = n001 + u * (n101 - n001)
        d = n011 + u * (n111 - n011)
        e = a + v * (b - a)
        f = c + v * (d - c)
        return e + w * (f - e)

    def fbm(self, x, y, z, octaves=6, lacunarity=2.0, gain=0.5):
        """Fractal Brownian motion: a sum of octaves, normalised to ~[-1, 1]."""
        total = 0.0
        amp = 1.0
        norm = 0.0
        freq = 1.0
        for i in range(octaves):
            # offset each octave so lattice zeros do not line up
            total += amp * self.noise(x * freq + 17.3 * i, y * freq - 9.1 * i, z * freq + 3.7 * i)
            norm += amp
            amp *= gain
            freq *= lacunarity
        return total / norm


def sphere_point(i, j, width, height):
    """Unit vector for the centre of equirectangular pixel ``(i, j)``.

    Returns ``(x, y, z, lat)`` with latitude in radians (+north).
    """
    lon = (i + 0.5) / width * 2.0 * math.pi - math.pi
    lat = math.pi / 2.0 - (j + 0.5) / height * math.pi
    cl = math.cos(lat)
    return cl * math.cos(lon), cl * math.sin(lon), math.sin(lat), lat


def fbm_sphere_grid(perlin, width, height, frequency=1.5, octaves=6, gain=0.5):
    """Sample fBm over a whole equirectangular grid (row-major list)."""
    out = []
    for j in range(height):
        for i in range(width):
            x, y, z, _ = sphere_point(i, j, width, height)
            out.append(perlin.fbm(x * frequency, y * frequency, z * frequency, octaves, 2.0, gain))
    return out
