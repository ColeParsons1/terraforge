import unittest

from terraforge.noise import Perlin3, fbm_sphere_grid, sphere_point
from terraforge.tectonics import generate_plates


class NoiseTests(unittest.TestCase):
    def test_seeded_determinism(self):
        a, b, c = Perlin3(5), Perlin3(5), Perlin3(6)
        pts = [(0.3, 1.7, -2.2), (10.5, 3.25, 0.1), (-4.4, -0.9, 7.7)]
        self.assertEqual([a.noise(*p) for p in pts], [b.noise(*p) for p in pts])
        self.assertNotEqual([a.noise(*p) for p in pts], [c.noise(*p) for p in pts])

    def test_matches_reference_perlin_formula(self):
        # straightforward textbook evaluation, to pin the table-driven fast path
        import math
        from terraforge.noise import _GRAD
        p = Perlin3(11)
        perm = p.perm

        def ref(x, y, z):
            X, Y, Z = int(math.floor(x)) & 255, int(math.floor(y)) & 255, int(math.floor(z)) & 255
            x, y, z = x - math.floor(x), y - math.floor(y), z - math.floor(z)
            fade = lambda t: t * t * t * (t * (t * 6 - 15) + 10)
            u, v, w = fade(x), fade(y), fade(z)
            g = lambda h, a, b, c: _GRAD[h & 15][0] * a + _GRAD[h & 15][1] * b + _GRAD[h & 15][2] * c
            lerp = lambda t, a, b: a + t * (b - a)
            A, B = perm[X] + Y, perm[X + 1] + Y
            AA, AB, BA, BB = perm[A] + Z, perm[A + 1] + Z, perm[B] + Z, perm[B + 1] + Z
            return lerp(w, lerp(v, lerp(u, g(perm[AA], x, y, z), g(perm[BA], x - 1, y, z)),
                                lerp(u, g(perm[AB], x, y - 1, z), g(perm[BB], x - 1, y - 1, z))),
                        lerp(v, lerp(u, g(perm[AA + 1], x, y, z - 1), g(perm[BA + 1], x - 1, y, z - 1)),
                             lerp(u, g(perm[AB + 1], x, y - 1, z - 1), g(perm[BB + 1], x - 1, y - 1, z - 1))))

        for i in range(300):
            pt = (i * 0.731 - 90.0, i * -0.377 + 13.0, (i * 1.913) % 50.0 - 25.0)
            self.assertEqual(p.noise(*pt), ref(*pt))

    def test_zero_at_lattice_points_and_bounded(self):
        p = Perlin3(1)
        self.assertEqual(p.noise(3.0, -2.0, 7.0), 0.0)
        vals = [p.fbm(i * 0.173, i * 0.311, i * 0.071) for i in range(500)]
        self.assertTrue(all(-1.0 <= v <= 1.0 for v in vals))
        self.assertGreater(max(vals) - min(vals), 0.3)

    def test_sphere_grid_wraps_east_west(self):
        w, h = 64, 32
        g = fbm_sphere_grid(Perlin3(2), w, h, frequency=1.5, octaves=4)
        # neighbouring columns across the seam differ about as much as any neighbours
        seam = max(abs(g[j * w] - g[j * w + w - 1]) for j in range(h))
        inner = max(abs(g[j * w + 10] - g[j * w + 11]) for j in range(h))
        self.assertLess(seam, 3 * inner + 1e-9)

    def test_sphere_point_is_unit_and_latitudes_ordered(self):
        x, y, z, lat = sphere_point(0, 0, 16, 8)
        self.assertAlmostEqual(x * x + y * y + z * z, 1.0)
        self.assertGreater(lat, sphere_point(0, 7, 16, 8)[3])


class PlateTests(unittest.TestCase):
    def test_plate_field_shapes_and_determinism(self):
        a = generate_plates(48, 24, seed=3, n_plates=8)
        b = generate_plates(48, 24, seed=3, n_plates=8)
        self.assertEqual(a.plate_id, b.plate_id)
        self.assertEqual(a.uplift, b.uplift)
        self.assertEqual(len(a.plate_id), 48 * 24)
        self.assertTrue(set(a.plate_id) <= set(range(8)))
        self.assertGreater(len(set(a.plate_id)), 3)

    def test_continental_crust_is_higher(self):
        f = generate_plates(48, 24, seed=4, n_plates=10)
        cont = [f.base[k] for k in range(len(f.base)) if f.plates[f.plate_id[k]].continental]
        ocean = [f.base[k] for k in range(len(f.base)) if not f.plates[f.plate_id[k]].continental]
        self.assertGreater(sum(cont) / len(cont), sum(ocean) / len(ocean))

    def test_plate_count_is_validated(self):
        for bad in (0, 1, 256):
            with self.assertRaises(ValueError) as cm:
                generate_plates(32, 16, seed=1, n_plates=bad)
            self.assertIn("plate count", str(cm.exception))
        self.assertEqual(len(generate_plates(32, 16, seed=1, n_plates=2).plates), 2)


if __name__ == "__main__":
    unittest.main()
