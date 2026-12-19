import math
import unittest

from terraforge import generate_world
from terraforge import climate, hydrology


class WorldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = generate_world(seed=7, width=96)

    def test_determinism(self):
        again = generate_world(seed=7, width=96)
        self.assertEqual(self.world.elevation, again.elevation)
        self.assertEqual(self.world.biome, again.biome)
        self.assertEqual(self.world.river, again.river)
        other = generate_world(seed=8, width=96)
        self.assertNotEqual(self.world.elevation, other.elevation)

    def test_elevation_in_unit_interval(self):
        e = self.world.elevation
        self.assertEqual(len(e), 96 * 48)
        self.assertTrue(all(0.0 <= v <= 1.0 for v in e))
        self.assertEqual(min(e), 0.0)
        self.assertEqual(max(e), 1.0)

    def test_ocean_fraction_close_to_target(self):
        self.assertAlmostEqual(self.world.ocean_fraction(), 0.62, delta=0.02)

    def test_biome_totals(self):
        w = self.world
        counts = w.biome_counts()
        self.assertEqual(sum(counts), w.size)
        self.assertAlmostEqual(sum(w.biome_areas()), 1.0, places=9)
        self.assertTrue(all(0 <= b < len(climate.BIOMES) for b in w.biome))
        ocean_ids = {0, 1, 2}
        for k in range(w.size):
            self.assertEqual(w.ocean[k], w.biome[k] in ocean_ids)

    def test_downstream_accumulation_monotonic(self):
        w = self.world
        for i, d in enumerate(w.downstream):
            if d >= 0:
                # ocean outlets receive no rain of their own, so may only tie
                self.assertGreaterEqual(w.accumulation[d], w.accumulation[i])
                if not w.ocean[d]:
                    self.assertGreater(w.accumulation[d], w.accumulation[i])
                self.assertLess(w.filled[d], w.filled[i])

    def test_every_land_cell_drains_to_the_sea(self):
        w = self.world
        for i in range(w.size):
            if w.ocean[i]:
                self.assertEqual(w.downstream[i], -1)
                continue
            k, steps = i, 0
            while w.downstream[k] >= 0:
                k = w.downstream[k]
                steps += 1
                self.assertLess(steps, w.size)
            self.assertTrue(w.ocean[k])

    def test_rainfall_is_conserved_at_outlets(self):
        w = self.world
        delivered = sum(w.accumulation[k] - w.rain[k] for k in range(w.size) if w.ocean[k])
        self.assertAlmostEqual(delivered, sum(w.rain), places=6)

    def test_rivers_only_on_land_above_threshold(self):
        w = self.world
        self.assertGreater(sum(w.river), 0)
        for k in range(w.size):
            if w.river[k]:
                self.assertFalse(w.ocean[k])
                self.assertGreaterEqual(w.accumulation[k], w.river_threshold)

    def test_temperature_decreases_with_latitude_in_world(self):
        w = self.world
        # mean ocean-surface temperature per row, equator outwards (north half)
        rows = []
        for j in range(w.height // 2):
            vals = [w.temperature[j * w.width + i] for i in range(w.width) if w.ocean[j * w.width + i]]
            if vals:
                rows.append((abs(w.lats[j]), sum(vals) / len(vals)))
        rows.sort()
        temps = [t for _, t in rows]
        self.assertEqual(temps, sorted(temps, reverse=True))


class ClimateTests(unittest.TestCase):
    def test_temperature_decreases_with_latitude(self):
        lats = [math.radians(d) for d in range(0, 91, 5)]
        t = [climate.temperature_at(l, 0.6, 0.5) for l in lats]
        self.assertTrue(all(a > b for a, b in zip(t, t[1:])))
        self.assertGreater(climate.sea_level_temperature(0.0), 25)
        self.assertLess(climate.sea_level_temperature(math.pi / 2), -15)

    def test_altitude_cools(self):
        self.assertGreater(climate.temperature_at(0.3, 0.55, 0.5), climate.temperature_at(0.3, 0.95, 0.5))
        self.assertEqual(climate.temperature_at(0.3, 0.2, 0.5), climate.temperature_at(0.3, 0.4, 0.5))

    def test_prevailing_wind_bands(self):
        self.assertEqual(climate.wind_direction(math.radians(10)), -1)
        self.assertEqual(climate.wind_direction(math.radians(45)), 1)
        self.assertEqual(climate.wind_direction(math.radians(-45)), 1)
        self.assertEqual(climate.wind_direction(math.radians(75)), -1)

    def test_whittaker_lookup(self):
        name = lambda t, m, e=0.6: climate.BIOMES[climate.biome_index(t, m, e, 0.5)][0]
        self.assertEqual(name(26, 0.05), "hot desert")
        self.assertEqual(name(26, 0.3), "savanna")
        self.assertEqual(name(26, 0.9), "tropical rainforest")
        self.assertEqual(name(14, 0.3), "temperate grassland")
        self.assertEqual(name(14, 0.55), "temperate forest")
        self.assertEqual(name(4, 0.5), "boreal forest")
        self.assertEqual(name(-5, 0.5), "tundra")
        self.assertEqual(name(-20, 0.5), "ice sheet")
        self.assertEqual(name(10, 0.5, 0.95), "alpine")
        self.assertEqual(name(20, 0.5, 0.3), "deep ocean")
        self.assertEqual(name(20, 0.5, 0.47), "shallow sea")
        self.assertEqual(name(-20, 0.5, 0.4), "sea ice")

    def test_rain_shadow(self):
        # one row, westerlies (lat 45): ocean then a ridge then lowland
        w, h = 40, 1
        elev = [0.2] * 5 + [0.55 + 0.04 * i for i in range(8)] + [0.6] * 27
        ocean = [e <= 0.5 for e in elev]
        m = climate.moisture_grid(elev, ocean, 0.5, w, h, [math.radians(45)])
        windward = sum(m[5:13]) / 8
        lee = sum(m[25:35]) / 10
        self.assertGreater(windward, lee)

    def _two_coast_row(self, first_ocean_temp):
        # westerlies row: warm sea, rainy coastal plain, a long warm sea, more land
        w = 60
        elev = [0.2] * 5 + [0.6] * 15 + [0.2] * 25 + [0.6] * 15
        ocean = [e <= 0.5 for e in elev]
        temps = [25.0] * w
        temps[0] = first_ocean_temp
        return climate.wind_precipitation(elev, ocean, 0.5, w, 1, [math.radians(45)], temps)

    def test_sea_recharges_by_its_own_temperature(self):
        # only the first ocean cell differs; after 25 warm sea cells the second
        # coast must get (nearly) the same rain either way
        cold, warm = self._two_coast_row(-30.0), self._two_coast_row(25.0)
        second_cold, second_warm = sum(cold[45:60]), sum(warm[45:60])
        self.assertAlmostEqual(second_cold / second_warm, 1.0, delta=0.02)

    def test_cold_sea_gives_less_rain_than_warm_sea(self):
        w = 30
        elev = [0.2] * 10 + [0.6] * 20
        ocean = [e <= 0.5 for e in elev]
        lat = [math.radians(45)]
        wet = climate.wind_precipitation(elev, ocean, 0.5, w, 1, lat, [25.0] * w)
        dry = climate.wind_precipitation(elev, ocean, 0.5, w, 1, lat, [-20.0] * w)
        self.assertGreater(sum(wet[10:]), 2 * sum(dry[10:]))


class HydrologyTests(unittest.TestCase):
    def test_pit_is_filled_and_drains(self):
        w, h = 5, 3
        elev = [0.0, 0.5, 0.5, 0.5, 0.5,
                0.0, 0.5, 0.1, 0.5, 0.5,
                0.0, 0.5, 0.5, 0.5, 0.5]
        ocean = [e == 0.0 for e in elev]
        filled = hydrology.fill_depressions(elev, w, h, ocean)
        self.assertTrue(all(f >= e for f, e in zip(filled, elev)))
        self.assertGreaterEqual(filled[7], 0.5)
        down = hydrology.flow_directions(filled, w, h, ocean)
        self.assertTrue(all(d >= 0 for d, o in zip(down, ocean) if not o))
        acc = hydrology.flow_accumulation(filled, down, [1.0] * (w * h))
        self.assertAlmostEqual(sum(acc[k] - 1.0 for k in range(w * h) if ocean[k]), 12.0)

    def test_neighbors_wrap_east_west_only(self):
        nb = sorted(j for j, _ in hydrology.neighbors(0, 4, 3))
        self.assertEqual(nb, [1, 3, 4, 5, 7])


if __name__ == "__main__":
    unittest.main()
