import contextlib
import io
import unittest

from terraforge import generate_world
from terraforge.cli import main
from terraforge.erosion import stream_power_incision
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


if __name__ == "__main__":
    unittest.main()
