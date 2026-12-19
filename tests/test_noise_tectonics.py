import unittest

from terraforge.noise import Perlin3, fbm_sphere_grid, sphere_point
from terraforge.tectonics import generate_plates


class NoiseTests(unittest.TestCase):
    def test_seeded_determinism(self):
        a, b, c = Perlin3(5), Perlin3(5), Perlin3(6)
        pts = [(0.3, 1.7, -2.2), (10.5, 3.25, 0.1), (-4.4, -0.9, 7.7)]
        self.assertEqual([a.noise(*p) for p in pts], [b.noise(*p) for p in pts])
        self.assertNotEqual([a.noise(*p) for p in pts], [c.noise(*p) for p in pts])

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
