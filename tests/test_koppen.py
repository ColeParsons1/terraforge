import contextlib
import io
import math
import unittest

from terraforge import generate_world
from terraforge.cli import main
from terraforge.koppen import KOPPEN, annual_precip_mm, classify, monthly_precip_shares

N, S = math.radians(40), math.radians(-40)


class KoppenClassifyTests(unittest.TestCase):
    def test_tropical_classes(self):
        self.assertEqual(classify([27] * 12, [200] * 12, 0.05), "Af")
        self.assertEqual(classify([27] * 12, [300] * 10 + [40, 40], 0.05), "Am")
        self.assertEqual(classify([27] * 12, [5, 5, 10, 60, 150, 250, 300, 300, 250, 120, 20, 5], 0.2), "Aw")

    def test_arid_classes(self):
        self.assertEqual(classify([25] * 12, [5] * 12, N), "BWh")
        self.assertEqual(classify([12] * 12, [30] * 12, N), "BSk")

    def test_temperate_and_continental_classes(self):
        temps = [5, 6, 9, 12, 16, 20, 23, 23, 19, 14, 9, 6]
        self.assertEqual(classify(temps, [80] * 12, N), "Cfa")
        # Mediterranean: dry northern summer
        self.assertEqual(classify(temps, [100, 90, 80, 50, 25, 10, 5, 5, 20, 60, 90, 110], N), "Csa")
        # the same rainfall is a wet-summer regime in the southern hemisphere
        self.assertNotEqual(classify(temps, [100, 90, 80, 50, 25, 10, 5, 5, 20, 60, 90, 110], S)[1], "s")
        cold = [-15, -12, -5, 3, 10, 15, 18, 16, 10, 3, -5, -12]
        self.assertEqual(classify(cold, [50] * 12, math.radians(55)), "Dfb")
        self.assertEqual(classify([-45, -40, -25, -10, 2, 12, 15, 11, 2, -12, -32, -42], [30] * 12,
                                  math.radians(65)), "Dfd")

    def test_polar_classes(self):
        self.assertEqual(classify([-20] * 6 + [5] * 6, [30] * 12, math.radians(75)), "ET")
        self.assertEqual(classify([-30] * 12, [10] * 12, math.radians(85)), "EF")

    def test_precip_shares_average_one_and_follow_the_sun(self):
        for deg in (-50, -10, 0, 12, 35, 70):
            shares = monthly_precip_shares(math.radians(deg))
            self.assertAlmostEqual(sum(shares) / 12, 1.0, places=12)
            self.assertTrue(all(s > 0 for s in shares))
        # 12 N: wet when the sun is north (July), dry in January
        sh = monthly_precip_shares(math.radians(12))
        self.assertGreater(sh[6], 2 * sh[0])
        self.assertEqual(monthly_precip_shares(0.5, tilt=0.0), [1.0] * 12)
        self.assertAlmostEqual(annual_precip_mm(0.5), 650.0)


class KoppenWorldTests(unittest.TestCase):
    def test_world_classes_cover_land_only_and_areas_sum_to_one(self):
        w = generate_world(seed=6, width=64)
        self.assertEqual(len(w.koppen), w.size)
        for k in range(w.size):
            self.assertEqual(w.koppen[k] == 0, w.ocean[k])
        self.assertAlmostEqual(sum(w.koppen_areas()), 1.0, places=9)
        self.assertGreater(len(set(w.koppen)), 6)

    def test_no_seasonal_classes_without_tilt(self):
        w = generate_world(seed=6, width=64, tilt=0.0)
        codes = {KOPPEN[c][0] for c in w.koppen}
        self.assertFalse([c for c in codes if c[0] in "CD" and c[1] in "sw"], codes)

    def test_cli_tilt(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(main(["generate", "--size", "32", "--tilt", "10", "--out", ""]), 0)
        self.assertIn("axial tilt 10.0 deg", buf.getvalue())
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["generate", "--size", "32", "--tilt", "75", "--out", ""]), 2)
        self.assertIn("axial tilt", err.getvalue())


if __name__ == "__main__":
    unittest.main()
