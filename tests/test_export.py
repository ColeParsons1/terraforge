import contextlib
import io
import os
import struct
import tempfile
import unittest
import zlib

from terraforge import generate_world
from terraforge.cli import main
from terraforge.export import LAYERS, layer_rgb, png_bytes, write_png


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
