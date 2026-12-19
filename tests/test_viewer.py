import base64
import contextlib
import io
import json
import os
import re
import tempfile
import unittest

from terraforge import generate_world
from terraforge.cli import main
from terraforge.koppen import KOPPEN
from terraforge.viewer import build_html, encode_layers


class ViewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = generate_world(seed=3, width=64)

    def test_layers_are_one_byte_per_cell(self):
        layers = encode_layers(self.world)
        for name in ("elevation", "temperature", "moisture", "biome", "water", "plate", "koppen"):
            self.assertEqual(len(base64.b64decode(layers[name])), self.world.size, name)
        water = base64.b64decode(layers["water"])
        for k in range(self.world.size):
            self.assertEqual(water[k] == 255, self.world.lake[k])
            self.assertEqual(0 < water[k] < 255, self.world.river[k] and not self.world.lake[k])

    def test_viewer_decides_ocean_from_biome_not_quantised_elevation(self):
        # seed 3 has low coastal land that rounds down to the sea-level byte,
        # so the viewer must not use "elevation byte <= sea byte" as the ocean test
        world = self.world
        layers = encode_layers(world)
        elev, biome = base64.b64decode(layers["elevation"]), base64.b64decode(layers["biome"])
        sea = int(round(world.sea_level * 255))
        self.assertTrue(any(elev[k] <= sea and not world.ocean[k] for k in range(world.size)))
        self.assertTrue(all((biome[k] <= 2) == world.ocean[k] for k in range(world.size)))
        html = build_html(world)
        self.assertIn("isOcean", html)
        self.assertNotIn("e <= SEA", html)
        self.assertNotIn("e8 > SEA", html)

    def test_html_is_self_contained(self):
        html = build_html(self.world)
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertNotIn("<script src", html)
        data = json.loads(re.search(r"const DATA = (\{.*?\});\n", html, re.S).group(1))
        self.assertEqual(data["meta"]["w"], 64)
        self.assertEqual(sum(b[2] for b in data["meta"]["biomes"]), self.world.size)
        self.assertEqual(len(data["meta"]["koppen"]), len(KOPPEN))
        self.assertAlmostEqual(sum(c[2] for c in data["meta"]["koppen"]), 1.0, places=3)
        self.assertEqual(base64.b64decode(data["layers"]["koppen"]), bytes(self.world.koppen))
        self.assertEqual(len(data["meta"]["towns"]), 12)
        self.assertEqual([t[2] for t in data["meta"]["towns"]], list(range(1, 13)))
        for x, y, _, _ in data["meta"]["towns"]:
            self.assertFalse(self.world.ocean[y * self.world.width + x])
        none = json.loads(re.search(r"const DATA = (\{.*?\});\n", build_html(self.world, settlements=0), re.S).group(1))
        self.assertEqual(none["meta"]["towns"], [])
        for label in ("Biomes", "Elevation", "Temperature", "Moisture", "Koppen", "rivers", "settlements",
                      'id="globe"', "drag to rotate"):
            self.assertIn(label, html)

    def test_cli_generate(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "w.html")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = main(["generate", "--seed", "5", "--size", "48", "--out", out, "--ascii", "24"])
            self.assertEqual(rc, 0)
            self.assertIn("biomes", buf.getvalue())
            self.assertGreater(os.path.getsize(out), 5000)

    def test_cli_rejects_tiny_world(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = main(["generate", "--size", "8", "--out", ""])
        self.assertEqual(rc, 2)
        self.assertIn("too small", err.getvalue())

    def test_cli_rejects_bad_plate_count(self):
        for bad in ("0", "300"):
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                rc = main(["generate", "--size", "32", "--plates", bad, "--out", ""])
            self.assertEqual(rc, 2)
            self.assertIn("plate count must be between 2 and 255", err.getvalue())


if __name__ == "__main__":
    unittest.main()
