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
from terraforge.viewer import build_html, encode_layers


class ViewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = generate_world(seed=3, width=64)

    def test_layers_are_one_byte_per_cell(self):
        layers = encode_layers(self.world)
        for name in ("elevation", "temperature", "moisture", "biome", "water", "plate"):
            self.assertEqual(len(base64.b64decode(layers[name])), self.world.size, name)
        water = base64.b64decode(layers["water"])
        for k in range(self.world.size):
            self.assertEqual(water[k] == 255, self.world.lake[k])
            self.assertEqual(0 < water[k] < 255, self.world.river[k] and not self.world.lake[k])

    def test_html_is_self_contained(self):
        html = build_html(self.world)
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertNotIn("<script src", html)
        data = json.loads(re.search(r"const DATA = (\{.*?\});\n", html, re.S).group(1))
        self.assertEqual(data["meta"]["w"], 64)
        self.assertEqual(sum(b[2] for b in data["meta"]["biomes"]), self.world.size)
        for label in ("Biomes", "Elevation", "Temperature", "Moisture", "rivers"):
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
