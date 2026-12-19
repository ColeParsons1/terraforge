import math
import unittest

from terraforge import climate, seasons


class SeasonTests(unittest.TestCase):
    def test_annual_mean_matches_the_annual_model(self):
        for deg in (-70, -35, 0, 20, 55, 85):
            lat = math.radians(deg)
            for e in (0.3, 0.6, 0.9):
                months = [seasons.monthly_temperature_at(lat, e, 0.5, m) for m in range(12)]
                self.assertAlmostEqual(sum(months) / 12, climate.temperature_at(lat, e, 0.5), places=9)

    def test_every_month_cools_with_latitude_and_altitude(self):
        lats = [math.radians(d) for d in range(0, 91, 3)]
        for m in range(12):
            for e in (0.4, 0.7):       # ocean surface and land
                north = [seasons.monthly_temperature_at(l, e, 0.5, m) for l in lats]
                south = [seasons.monthly_temperature_at(-l, e, 0.5, m) for l in lats]
                self.assertTrue(all(a > b for a, b in zip(north, north[1:])), (m, e))
                self.assertTrue(all(a > b for a, b in zip(south, south[1:])), (m, e))
            self.assertGreater(seasons.monthly_temperature_at(0.6, 0.6, 0.5, m),
                               seasons.monthly_temperature_at(0.6, 0.9, 0.5, m))

    def test_hemispheres_have_opposite_seasons_and_land_swings_more(self):
        lat = math.radians(50)
        jul, jan = 6, 0
        t = lambda l, e, m: seasons.monthly_temperature_at(l, e, 0.5, m)
        self.assertGreater(t(lat, 0.6, jul), t(lat, 0.6, jan))
        self.assertLess(t(-lat, 0.6, jul), t(-lat, 0.6, jan))
        land_range = t(lat, 0.6, jul) - t(lat, 0.6, jan)
        sea_range = t(lat, 0.4, jul) - t(lat, 0.4, jan)
        self.assertGreater(land_range, 2 * sea_range)
        self.assertEqual(t(0.0, 0.6, jul), t(0.0, 0.6, jan))

    def test_zero_tilt_has_no_seasons(self):
        lat = math.radians(60)
        vals = {round(seasons.monthly_temperature_at(lat, 0.6, 0.5, m, tilt=0.0), 12) for m in range(12)}
        self.assertEqual(len(vals), 1)
        self.assertAlmostEqual(math.degrees(seasons.declination(6)), seasons.EARTH_TILT)

    def test_grid_shape_and_validation(self):
        lats = [math.radians(60), math.radians(-60)]
        g = seasons.monthly_temperature_grid([0.6] * 4, 0.5, 2, 2, lats)
        self.assertEqual((len(g), len(g[0])), (12, 4))
        self.assertGreater(g[6][0], g[0][0])
        with self.assertRaises(ValueError):
            seasons.monthly_temperature_grid([0.6] * 4, 0.5, 2, 2, lats, tilt=90)


if __name__ == "__main__":
    unittest.main()
