import contextlib
import io
import unittest

from terraforge import generate_world
from terraforge.cli import main
from terraforge.erosion import stream_power_incision, talus_for_width, thermal_weathering
from terraforge.verify import check_world


class StreamPowerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plain = generate_world(seed=9, width=64)
        cls.eroded = generate_world(seed=9, width=64, erosion_steps=8)

    def test_only_lowers_land_and_keeps_the_sea(self):
        a, b = self.plain, self.eroded
        self.assertEqual(a.ocean, b.ocean)
        for k in range(a.size):
            if a.ocean[k]:
                self.assertEqual(a.elevation[k], b.elevation[k])
            else:
                self.assertLessEqual(b.elevation[k], a.elevation[k])
                self.assertGreater(b.elevation[k], b.sea_level)
        self.assertLess(sum(b.elevation), sum(a.elevation))

    def test_big_rivers_cut_deeper_than_hillslopes(self):
        a, b = self.plain, self.eroded
        land = [k for k in range(a.size) if not a.ocean[k] and not a.lake[k]]
        land.sort(key=lambda k: a.accumulation[k])
        q = len(land) // 10
        cut = lambda ks: sum(a.elevation[k] - b.elevation[k] for k in ks) / len(ks)
        self.assertGreater(cut(land[-q:]), 3 * cut(land[:q]))

    def test_eroded_world_keeps_every_physical_guarantee(self):
        self.assertEqual(check_world(self.eroded, ocean_target=0.62), [])
        self.assertEqual(self.eroded.erosion_steps, 8)

    def test_deterministic_and_zero_steps_is_identity(self):
        again = generate_world(seed=9, width=64, erosion_steps=8)
        self.assertEqual(again.elevation, self.eroded.elevation)
        w = self.plain
        same = stream_power_incision(w.elevation, w.width, w.height, w.ocean, w.rain, w.sea_level, steps=0)
        self.assertEqual(same, w.elevation)
        with self.assertRaises(ValueError):
            stream_power_incision(w.elevation, w.width, w.height, w.ocean, w.rain, w.sea_level, steps=-1)

    def test_cli_erosion_flag(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["generate", "--seed", "4", "--size", "32", "--erosion", "3", "--out", ""])
        self.assertEqual(rc, 0)
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = main(["generate", "--size", "32", "--erosion", "-2", "--out", ""])
        self.assertEqual(rc, 2)
        self.assertIn("erosion steps", err.getvalue())


class ThermalWeatheringTests(unittest.TestCase):
    def test_cliff_slumps_and_land_mass_is_conserved(self):
        w, h = 8, 4
        elev = [0.1] * 2 + [0.3] * 3 + [0.9] * 3
        elev = elev * h
        ocean = [e < 0.2 for e in elev]
        out = thermal_weathering(elev, w, h, ocean, steps=20, talus=0.05)
        land = [k for k in range(w * h) if not ocean[k]]
        self.assertAlmostEqual(sum(out[k] for k in land), sum(elev[k] for k in land), places=12)
        for k in range(w * h):
            if ocean[k]:
                self.assertEqual(out[k], elev[k])
        # the 0.6 step between columns 4 and 5 is worn down toward the talus slope
        self.assertLess(out[5] - out[4], 0.3)
        self.assertLess(max(out), 0.9)

    def test_gentle_slopes_are_left_alone(self):
        w, h = 8, 4
        elev = [0.3 + 0.01 * (k // w) for k in range(w * h)]  # rows: no east-west wrap step
        ocean = [False] * (w * h)
        self.assertEqual(thermal_weathering(elev, w, h, ocean, steps=5, talus=0.05), elev)

    def test_validation_and_talus_scaling(self):
        with self.assertRaises(ValueError):
            thermal_weathering([0.5] * 4, 2, 2, [False] * 4, steps=-1)
        with self.assertRaises(ValueError):
            thermal_weathering([0.5] * 4, 2, 2, [False] * 4, rate=0.0)
        self.assertAlmostEqual(talus_for_width(128), 2 * talus_for_width(256))

    def test_weathered_world_keeps_every_physical_guarantee(self):
        plain = generate_world(seed=9, width=64)
        w = generate_world(seed=9, width=64, erosion_steps=3, weathering_steps=4)
        self.assertEqual(w.ocean, plain.ocean)
        self.assertEqual(check_world(w, ocean_target=0.62), [])
        self.assertTrue(all(0.0 <= e <= 1.0 for e in w.elevation))


if __name__ == "__main__":
    unittest.main()
