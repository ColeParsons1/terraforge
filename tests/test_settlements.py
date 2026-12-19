import contextlib
import io
import math
import unittest

from terraforge import generate_world
from terraforge.cli import main
from terraforge.settlements import habitability, place_settlements


def gc_deg(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    c = math.sin(la1) * math.sin(la2) + math.cos(la1) * math.cos(la2) * math.cos(lo1 - lo2)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


class SettlementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = generate_world(seed=7, width=96)

    def test_habitability_is_zero_on_water_and_ice(self):
        w = self.world
        score = habitability(w)
        for k in range(w.size):
            if w.ocean[k] or w.lake[k] or w.biome[k] == 3:
                self.assertEqual(score[k], 0.0)
        self.assertGreater(max(score), 1.0)

    def test_sites_are_habitable_ranked_and_spaced(self):
        w = self.world
        towns = place_settlements(w, 10, min_spacing_deg=15.0)
        self.assertEqual(len(towns), 10)
        self.assertEqual([t.rank for t in towns], list(range(1, 11)))
        scores = [t.score for t in towns]
        self.assertEqual(scores, sorted(scores, reverse=True))
        for t in towns:
            self.assertFalse(w.ocean[t.cell])
            self.assertFalse(w.lake[t.cell])
        for i, a in enumerate(towns):
            for b in towns[i + 1:]:
                self.assertGreaterEqual(gc_deg(a, b), 15.0 - 1e-6)

    def test_fresh_water_is_favoured(self):
        towns = place_settlements(self.world, 8)
        self.assertGreaterEqual(sum(t.fresh_water or t.coastal for t in towns), 6)

    def test_deterministic_and_count_limits(self):
        a = [t.as_dict() for t in place_settlements(self.world, 6)]
        b = [t.as_dict() for t in place_settlements(self.world, 6)]
        self.assertEqual(a, b)
        self.assertEqual(place_settlements(self.world, 0), [])
        # huge spacing: only a handful fit on the planet
        self.assertLess(len(place_settlements(self.world, 50, min_spacing_deg=90.0)), 7)
        with self.assertRaises(ValueError):
            place_settlements(self.world, -1)

    def test_cli_lists_settlements(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["generate", "--seed", "7", "--size", "64", "--out", "", "--settlements", "4"])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("settlements (best sites", out)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith(("    1 ", "    4 "))]), 2)


if __name__ == "__main__":
    unittest.main()
