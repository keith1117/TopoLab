import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from p17_e5_pressure import Inadmissible, pressure_flags, watch_launch  # noqa: E402


def point(t=0, loads=3, pressure=2, swapouts=0, pageouts=0, swapins=0, idle=800):
    return dict(
        mono_ns=int(t * 1e9),
        load=[loads, 4, 4],
        pressure=pressure,
        cpu=[int(t * (1000 - idle)), 0, int(t * idle), 0],
        vm=dict(swapouts=swapouts, pageouts=pageouts, swapins=swapins),
    )


class Flow(unittest.TestCase):
    def test_original_trigger(self):
        a = point(0, 7.41)
        b = point(41.3, 11.59, swapouts=282464, pageouts=415)
        self.assertEqual(pressure_flags(b, a, b), ["load", "swapouts"])

    def test_initial(self):
        self.assertEqual(pressure_flags(point(), None, None), [])
        self.assertEqual(pressure_flags(point(0, 8), None, None), ["load"])
        self.assertEqual(pressure_flags(point(5, 3, 4), None, None), ["pressure"])

    def test_rates(self):
        self.assertEqual(
            pressure_flags(point(10), point(), point(10, swapouts=40960, pageouts=1280)),
            ["swapouts", "pageouts"],
        )
        self.assertEqual(
            pressure_flags(point(10), point(), point(10, swapouts=40959, pageouts=1279)), []
        )
        with self.assertRaises(ValueError):
            pressure_flags(point(), point(), point())
        with self.assertRaises(ValueError):
            pressure_flags(point(), point(swapouts=50), point(1, swapouts=40))

    def test_resume(self):
        points = iter([point(1), point(2), point(3)])
        checks = []
        t = watch_launch(
            point(0, 9),
            None,
            None,
            [],
            lambda: next(points),
            lambda sec: checks.append(sec),
            lambda: None,
        )
        self.assertEqual(checks, [1.0, 1.0])
        self.assertTrue(t["ok"])
        self.assertEqual(len(t["windows"]), 2)

    def test_unstable(self):
        points = iter([point(1), point(2, loads=9), point(3), point(4), point(5)])
        t = watch_launch(
            point(0, 9), None, None, [], lambda: next(points), lambda sec: None, lambda: None
        )
        self.assertTrue(t["ok"])
        self.assertEqual(len(t["windows"]), 4)

    def test_bound(self):
        points = iter(point(i, loads=9) for i in range(1, 91))
        record = []
        with self.assertRaises(Inadmissible):
            watch_launch(
                point(0, 9),
                None,
                None,
                record,
                lambda: next(points),
                lambda sec: None,
                lambda: None,
            )
        self.assertFalse(record[0]["ok"])
        self.assertEqual(len(record[0]["windows"]), 30)
        with self.assertRaises(Inadmissible):
            watch_launch(
                point(30, 9),
                None,
                None,
                record,
                lambda: next(points),
                lambda sec: None,
                lambda: None,
            )
        self.assertEqual(len(record[1]["windows"]), 15)

    def test_no_delay(self):
        def never(*_):
            raise AssertionError()

        self.assertTrue(watch_launch(point(), None, None, [], never, never, lambda: None)["ok"])


if __name__ == "__main__":
    unittest.main()
