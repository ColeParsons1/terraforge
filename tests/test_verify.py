import contextlib
import io
import unittest

from terraforge import generate_world
from terraforge.cli import main
from terraforge.verify import check_world, parse_seeds, sweep


class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.world = generate_world(seed=5, width=48)

    def test_generated_world_passes(self):
        self.assertEqual(check_world(self.world, ocean_target=0.62), [])

    def test_detects_uphill_flow(self):
        w = self.world
        i = next(k for k in range(w.size) if w.downstream[k] >= 0 and not w.ocean[w.downstream[k]])
        d = w.downstream[i]
        w.filled = list(w.filled)
        w.filled[d] = w.filled[i] + 0.1
        problems = check_world(w)
        self.assertTrue(any("flows uphill" in p for p in problems), problems)

    def test_detects_land_that_never_drains(self):
        w = self.world
        i = next(k for k in range(w.size) if not w.ocean[k])
        w.downstream = list(w.downstream)
        w.downstream[i] = -1
        problems = check_world(w)
        self.assertTrue(any("never reaches the sea" in p for p in problems), problems)
        self.assertTrue(any("no downstream neighbour" in p for p in problems), problems)

    def test_detects_misclassified_and_out_of_range_cells(self):
        w = self.world
        k = next(k for k in range(w.size) if w.ocean[k])
        w.biome = list(w.biome)
        w.biome[k] = 7
        w.elevation = list(w.elevation)
        w.elevation[0] = 1.5
        problems = check_world(w)
        self.assertTrue(any("disagrees with the ocean mask" in p for p in problems), problems)
        self.assertTrue(any("outside [0, 1]" in p for p in problems), problems)

    def test_detects_lost_rain_and_off_target_ocean(self):
        w = self.world
        w.rain = [r * 1.01 for r in w.rain]
        problems = check_world(w, ocean_target=0.4)
        self.assertTrue(any("rain delivered" in p for p in problems), problems)
        self.assertTrue(any("ocean fraction" in p for p in problems), problems)

    def test_parse_seeds(self):
        self.assertEqual(parse_seeds("1-3,7"), [1, 2, 3, 7])
        self.assertEqual(parse_seeds("-2--1, 4"), [-2, -1, 4])
        for bad in ("", "a", "5-2", "1-x"):
            with self.assertRaises(ValueError):
                parse_seeds(bad)

    def test_sweep_reports_every_world(self):
        seen = []
        failures = sweep([1, 2], [32, 40], report=lambda s, n, dt, p: seen.append((s, n, p)))
        self.assertEqual(failures, 0)
        self.assertEqual([(s, n) for s, n, _ in seen], [(1, 32), (2, 32), (1, 40), (2, 40)])

    def test_sweep_covers_eroded_worlds(self):
        seen = []
        failures = sweep([3], [40], report=lambda s, n, dt, p: seen.append(p), erosion_steps=2,
                         weathering_steps=2)
        self.assertEqual((failures, seen), (0, [[]]))

    def test_cli_verify(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["verify", "--seeds", "1-2", "--sizes", "32"])
        self.assertEqual(rc, 0)
        self.assertIn("2/2 worlds passed every check", buf.getvalue())
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = main(["verify", "--sizes", "abc"])
        self.assertEqual(rc, 2)
        self.assertIn("--sizes", err.getvalue())


if __name__ == "__main__":
    unittest.main()
