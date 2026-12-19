"""Command-line interface: ``python3 -m terraforge generate --seed 42 ...``."""

import argparse
import json
import sys
import time

from .climate import BIOMES
from .koppen import KOPPEN
from .export import LAYERS, write_heightmap, write_png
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
    if args.ascii < 0:
        raise ValueError("--ascii needs a positive column count")
    if not 1 <= args.scale <= 16:
        raise ValueError("--scale must be between 1 and 16")
    t0 = time.time()
    world = generate_world(seed=args.seed, width=args.size, ocean_fraction=args.ocean,
                           n_plates=args.plates, erosion_steps=args.erosion,
                           weathering_steps=args.weathering, tilt=args.tilt)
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
    kareas = world.koppen_areas()
    land = 1.0 - kareas[0]
    top = sorted(range(1, len(KOPPEN)), key=lambda k: -kareas[k])[:8]
    print("koppen climates (share of land, axial tilt %.1f deg): %s" % (world.tilt, "  ".join(
        "%s %.0f%%" % (KOPPEN[k][0], 100.0 * kareas[k] / land) for k in top if kareas[k] > 0)))
    if args.settlements:
        from .settlements import place_settlements
        towns = place_settlements(world, args.settlements)
        print("settlements (best sites, spread over the land):")
        print("    #   lat     lon    score  water        biome")
        for t in towns:
            water = "+".join(n for n, f in (("river", t.fresh_water), ("coast", t.coastal)) if f) or "-"
            print("  %3d  %5.1f%s %6.1f%s  %5.2f  %-11s  %s" % (
                t.rank, abs(t.lat), "N" if t.lat >= 0 else "S", abs(t.lon), "E" if t.lon >= 0 else "W",
                t.score, water, BIOMES[world.biome[t.cell]][0]))
    if args.ascii:
        print(ascii_map(world, args.ascii))
    if args.png:
        size = write_png(args.png, world, args.layer, args.scale)
        print("wrote %s (%s layer, %dx%d px, %.1f KB)" % (args.png, args.layer, world.width * args.scale,
                                                           world.height * args.scale, size / 1024.0))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(world.report(), fh, indent=1, sort_keys=True)
            fh.write("\n")
        print("wrote %s (world report)" % args.json)
    if args.heightmap:
        size = write_heightmap(args.heightmap, world)
        print("wrote %s (16-bit heightmap, %.1f KB)" % (args.heightmap, size / 1024.0))
    if args.out:
        size = write_html(args.out, world)
        print("wrote %s (%.1f KB)" % (args.out, size / 1024.0))
    return 0


def _parse_sizes(text):
    try:
        sizes = [int(x) for x in text.split(",") if x.strip()]
    except ValueError:
        raise ValueError("--sizes must be a comma-separated list of widths, got %r" % text)
    if not sizes:
        raise ValueError("no sizes given")
    return sizes


def cmd_verify(args):
    from .verify import CHECKS, parse_seeds, sweep
    seeds = parse_seeds(args.seeds)
    sizes = _parse_sizes(args.sizes)
    print("terraforge verify: %d seeds x %d sizes, %d checks per world" % (len(seeds), len(sizes), len(CHECKS) + 1))
    t0 = time.time()
    bad_worlds = [0]

    def report(seed, size, dt, problems):
        status = "ok" if not problems else "%d violation(s)" % len(problems)
        if problems:
            bad_worlds[0] += 1
        if problems or args.verbose:
            print("  seed %-6d %4dx%-4d %5.2fs  %s" % (seed, size, max(8, size // 2), dt, status))
        for p in problems:
            print("      " + p)

    failures = sweep(seeds, sizes, ocean_fraction=args.ocean, n_plates=args.plates, report=report,
                     erosion_steps=args.erosion, weathering_steps=args.weathering)
    total = len(seeds) * len(sizes)
    print("%d/%d worlds passed every check in %.1fs" % (total - bad_worlds[0], total, time.time() - t0))
    return 1 if failures else 0


def build_parser():
    p = argparse.ArgumentParser(prog="terraforge", description="Procedural planet generator.")
    sub = p.add_subparsers(dest="command")
    g = sub.add_parser("generate", help="generate a world and write world.html")
    g.add_argument("--seed", type=int, default=42)
    g.add_argument("--size", type=int, default=256, help="map width in cells (height = width / 2)")
    g.add_argument("--ocean", type=float, default=0.62, help="fraction of the surface under water")
    g.add_argument("--plates", type=int, default=14)
    g.add_argument("--tilt", type=float, default=23.44, help="axial tilt in degrees (seasons)")
    g.add_argument("--erosion", type=int, default=0, metavar="STEPS",
                   help="stream-power erosion iterations to carve river valleys (default 0)")
    g.add_argument("--weathering", type=int, default=0, metavar="STEPS",
                   help="thermal weathering passes that slump over-steep slopes (default 0)")
    g.add_argument("--settlements", type=int, default=0, metavar="N",
                   help="place and list the N best settlement sites")
    g.add_argument("--ascii", type=int, nargs="?", const=96, default=0,
                   help="print an ASCII preview this many columns wide")
    g.add_argument("--out", default="world.html")
    g.add_argument("--png", metavar="FILE", help="also write a PNG image of one layer")
    g.add_argument("--json", metavar="FILE", help="also write a JSON report (parameters, summary, areas)")
    g.add_argument("--heightmap", metavar="FILE", help="also write a 16-bit PGM elevation heightmap")
    g.add_argument("--layer", default="biome", choices=LAYERS, help="layer for --png (default biome)")
    g.add_argument("--scale", type=int, default=2, help="pixels per cell in the PNG (default 2)")
    g.set_defaults(func=cmd_generate)
    v = sub.add_parser("verify", help="generate many worlds and check every physical guarantee")
    v.add_argument("--seeds", default="1-8", help="seed list, e.g. 1-8 or 3,7,11-14")
    v.add_argument("--sizes", default="48,96", help="comma-separated map widths")
    v.add_argument("--ocean", type=float, default=0.62)
    v.add_argument("--plates", type=int, default=14)
    v.add_argument("--erosion", type=int, default=0, metavar="STEPS")
    v.add_argument("--weathering", type=int, default=0, metavar="STEPS")
    v.add_argument("-v", "--verbose", action="store_true", help="print a line for every world")
    v.set_defaults(func=cmd_verify)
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
    except OSError as exc:
        print("error: cannot write %s: %s" % (exc.filename, exc.strerror), file=sys.stderr)
        return 2
