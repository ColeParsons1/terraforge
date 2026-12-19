import contextlib
import io
import os
import struct
import tempfile
import unittest
import zlib

from terraforge import generate_world
from terraforge.cli import main
from terraforge.export import LAYERS, heightmap_pgm, layer_rgb, png_bytes, write_png


def read_png(data):
    """Minimal decoder for the files we write: returns (w, h, rows of bytes)."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos, chunks = 8, {}
    while pos < len(data):
        n, = struct.unpack(">I", data[pos:pos + 4])
        tag, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + n]
        crc, = struct.unpack(">I", data[pos + 8 + n:pos + 12 + n])
        assert crc == zlib.crc32(tag + body) & 0xFFFFFFFF, tag
        chunks[tag] = chunks.get(tag, b"") + body
        pos += 12 + n
    w, h, depth, ctype = struct.unpack(">IIBB", chunks[b"IHDR"][:10])
    assert (depth, ctype) == (8, 2)
    raw = zlib.decompress(chunks[b"IDAT"])
    stride = 1 + 3 * w
    assert len(raw) == stride * h and b"IEND" in chunks
    return w, h, [raw[j * stride + 1:(j + 1) * stride] for j in range(h)]


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = generate_world(seed=2, width=64)

    def test_png_round_trip_and_scale(self):
        rgb = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (9, 8, 7)]
        w, h, rows = read_png(png_bytes(2, 2, rgb, scale=3))
        self.assertEqual((w, h), (6, 6))
        self.assertEqual(rows[0][:3], b"\xff\x00\x00")
        self.assertEqual(rows[2][9:12], b"\x00\xff\x00")
        self.assertEqual(rows[5][15:18], b"\x09\x08\x07")
        with self.assertRaises(ValueError):
            png_bytes(2, 2, rgb, scale=0)

    def test_every_layer_colours_every_cell(self):
        for layer in LAYERS:
            rgb = layer_rgb(self.world, layer)
            self.assertEqual(len(rgb), self.world.size, layer)
            self.assertTrue(all(len(c) == 3 and all(0 <= v <= 255 for v in c) for c in rgb), layer)
            self.assertGreater(len(set(rgb)), 3, layer)
        with self.assertRaises(ValueError):
            layer_rgb(self.world, "rainbow")

    def test_rivers_are_drawn_unless_disabled(self):
        w = self.world
        k = next(i for i in range(w.size) if w.river[i] and not w.lake[i])
        self.assertEqual(layer_rgb(w, "biome")[k], (40, 110, 210))
        self.assertNotEqual(layer_rgb(w, "biome", rivers=False)[k], (40, 110, 210))

    def test_write_png_matches_world_size(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m.png")
            write_png(path, self.world, "koppen", scale=2)
            with open(path, "rb") as fh:
                w, h, _ = read_png(fh.read())
        self.assertEqual((w, h), (128, 64))

    def test_heightmap_pgm_is_16_bit_elevation(self):
        w = self.world
        data = heightmap_pgm(w)
        parts = data.split(b"\n", 4)
        self.assertEqual(parts[0], b"P5")
        self.assertTrue(parts[1].startswith(b"# terraforge seed 2"))
        self.assertEqual(parts[2], b"%d %d" % (w.width, w.height))
        self.assertEqual(parts[3], b"65535")
        body = parts[4]
        self.assertEqual(len(body), 2 * w.size)
        vals = struct.unpack(">%dH" % w.size, body)
        self.assertEqual(max(vals), 65535)
        self.assertEqual(min(vals), 0)
        k = w.size // 2 + 5
        self.assertAlmostEqual(vals[k] / 65535.0, w.elevation[k], delta=1e-5)
        buf = io.StringIO()
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(buf):
            self.assertEqual(main(["generate", "--size", "32", "--out", "", "--heightmap",
                                   os.path.join(d, "h.pgm")]), 0)
        self.assertIn("16-bit heightmap", buf.getvalue())

    def test_json_report(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "w.json")
            with contextlib.redirect_stdout(io.StringIO()):
                rc = main(["generate", "--seed", "3", "--size", "32", "--ocean", "0.5", "--tilt", "12",
                           "--out", "", "--json", path])
            self.assertEqual(rc, 0)
            with open(path) as fh:
                rep = json.load(fh)
        self.assertEqual(rep["params"]["seed"], 3)
        self.assertEqual(rep["params"]["ocean_fraction"], 0.5)
        self.assertEqual(rep["params"]["tilt"], 12.0)
        self.assertEqual(sum(b["cells"] for b in rep["biomes"]), 32 * 16)
        self.assertAlmostEqual(sum(b["area"] for b in rep["biomes"]), 1.0, places=9)
        self.assertAlmostEqual(sum(c["area"] for c in rep["koppen"]), 1.0, places=9)
        self.assertAlmostEqual(rep["summary"]["ocean_fraction"], 0.5, delta=0.05)

    def test_cli_png_and_unwritable_path(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "b.png")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = main(["generate", "--size", "32", "--out", "", "--png", path, "--layer", "elevation",
                           "--scale", "1"])
            self.assertEqual(rc, 0)
            self.assertIn("elevation layer, 32x16 px", buf.getvalue())
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                rc = main(["generate", "--size", "32", "--out", "", "--png", os.path.join(d, "no", "x.png")])
            self.assertEqual(rc, 2)
            self.assertIn("cannot write", err.getvalue())


if __name__ == "__main__":
    unittest.main()
