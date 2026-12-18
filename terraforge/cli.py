"""Command-line interface: ``python3 -m terraforge generate --seed 42 ...``."""

import argparse
import sys
import time

from .climate import BIOMES
from .viewer import write_html
from .world import generate_world

# one character per biome id, plus '~' for rivers in the ASCII preview
ASCII = ".-:#,^%\"';*+&@A"


def ascii_map(world, cols=96):
    step_x = max(1, world.width // cols)
    step_y = step_x * 2
    lines = []
    for j in range(0, world.height, step_y):
        row = []
        for i in range(0, world.width, step_x):
            k = j * world.width + i
            row.append("~" if (world.river[k] or world.lake[k]) else ASCII[world.biome[k]])
        lines.append("".join(row))
    return "\n".join(lines)


def cmd_generate(args):
    t0 = time.time()
    world = generate_world(seed=args.seed, width=args.size, ocean_fraction=args.ocean,
                           n_plates=args.plates)
    dt = time.time() - t0
    s = world.summary()
    print("terraforge: seed %d, %dx%d cells, generated in %.1fs" % (args.seed, world.width, world.height, dt))
    print("plates: %d (%d continental)   ocean: %.1f%%   sea level: %.3f" % (
        s["plates"], s["continental_plates"], 100 * s["ocean_fraction"], s["sea_level"]))
    print("rivers: %d cells   lakes: %d cells   land temperature: %.1f .. %.1f C" % (
        s["river_cells"], s["lake_cells"], s["land_temp_min"], s["land_temp_max"]))
    print("biomes (area-weighted share of the surface):")
    counts = world.biome_counts()
    areas = world.biome_areas()
    print("  %s %-25s %6s  %6s" % (" ", "biome", "cells", "area"))
    for k, (name, _) in sorted(enumerate(BIOMES), key=lambda kv: -areas[kv[0]]):
        if counts[k]:
            print("  %s %-25s %6d  %5.1f%%" % (ASCII[k], name, counts[k], 100.0 * areas[k]))
    if args.ascii:
        print(ascii_map(world, args.ascii))
    if args.out:
        size = write_html(args.out, world)
        print("wrote %s (%.1f KB)" % (args.out, size / 1024.0))
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="terraforge", description="Procedural planet generator.")
    sub = p.add_subparsers(dest="command")
    g = sub.add_parser("generate", help="generate a world and write world.html")
    g.add_argument("--seed", type=int, default=42)
    g.add_argument("--size", type=int, default=256, help="map width in cells (height = width / 2)")
    g.add_argument("--ocean", type=float, default=0.62, help="fraction of the surface under water")
    g.add_argument("--plates", type=int, default=14)
    g.add_argument("--ascii", type=int, nargs="?", const=96, default=0,
                   help="print an ASCII preview this many columns wide")
    g.add_argument("--out", default="world.html")
    g.set_defaults(func=cmd_generate)
    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 1
    try:
        return args.func(args)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
