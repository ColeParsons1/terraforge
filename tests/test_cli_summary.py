import contextlib
import io
import unittest

from terraforge import generate_world, hydrology
from terraforge.cli import ASCII, ascii_map, main


class AsciiAndSummaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = generate_world(seed=4, width=64)

    def test_ascii_map_shape_and_symbols(self):
        w = self.world
        text = ascii_map(w, 32)
        lines = text.splitlines()
        self.assertEqual(len(lines), w.height // 4)
        self.assertTrue(all(len(l) == 32 for l in lines))
        self.assertTrue(set(text) <= set(ASCII + "~\n"))
        # full resolution: one character per cell, rivers marked
        full = ascii_map(w, 64).splitlines()
        self.assertEqual(len(full[0]), 64)
        k = next(i for i in range(w.size) if (w.river[i] or w.lake[i]) and (i // w.width) % 2 == 0)
        self.assertEqual(full[(k // w.width) // 2][k % w.width], "~")

    def test_summary_agrees_with_the_layers(self):
        w = self.world
        s = w.summary()
        self.assertEqual(s["river_cells"], sum(w.river))
        self.assertEqual(s["lake_cells"], sum(w.lake))
        self.assertEqual(s["plates"], 14)
        land_t = [w.temperature[k] for k in range(w.size) if not w.ocean[k]]
        self.assertEqual((s["land_temp_min"], s["land_temp_max"]), (min(land_t), max(land_t)))
        self.assertEqual(s["max_accumulation"], max(w.accumulation))

    def test_river_and_lake_masks(self):
        acc = [5.0, 1.0, 9.0, 3.0]
        ocean = [False, False, True, False]
        self.assertEqual(hydrology.river_mask(acc, ocean, 3.0), [True, False, False, True])
        elev = [0.5, 0.5, 0.1, 0.5]
        filled = [0.52, 0.505, 0.1, 0.5]
        self.assertEqual(hydrology.lake_mask(elev, filled, ocean), [True, False, False, False])

    def test_cli_rejects_bad_ascii_and_scale(self):
        for argv, msg in ((["--ascii", "-3"], "--ascii"), (["--scale", "0"], "--scale"),
                          (["--scale", "40"], "--scale")):
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                rc = main(["generate", "--size", "32", "--out", ""] + argv)
            self.assertEqual(rc, 2, argv)
            self.assertIn(msg, err.getvalue())

    def test_no_command_prints_help(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(main([]), 1)
        self.assertIn("generate", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
