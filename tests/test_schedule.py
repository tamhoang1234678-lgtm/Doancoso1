import unittest

from tutor_app.schedule import format_schedule, overlaps, parse_schedule, validate_slot


class ScheduleTests(unittest.TestCase):
    def test_parse_schedule_variants(self):
        full = parse_schedule("T2, T4 · 18:00 - 19:30")
        self.assertEqual(full.days, frozenset({"T2", "T4"}))
        self.assertEqual(full.start, 18 * 60)
        self.assertEqual(full.end, 19 * 60 + 30)

        days_only = parse_schedule("T2, T4")
        self.assertEqual(days_only.days, frozenset({"T2", "T4"}))
        self.assertIsNone(days_only.start)

        time_only = parse_schedule("18:00 - 19:30")
        self.assertEqual(time_only.days, frozenset())
        self.assertEqual(time_only.start, 18 * 60)

    def test_format_and_validate_schedule(self):
        self.assertEqual(format_schedule({"CN", "T2", "T4"}, "18:00", "19:30"), "T2, T4, CN · 18:00 - 19:30")
        with self.assertRaises(ValueError):
            validate_slot(parse_schedule("T2 · 19:30 - 18:00"))

    def test_overlaps(self):
        a = parse_schedule("T2, T4 · 18:00 - 19:30")
        b = parse_schedule("T4, T6 · 19:00 - 20:30")
        c = parse_schedule("T4 · 19:30 - 21:00")
        d = parse_schedule("T4")
        self.assertTrue(overlaps(a, b))
        self.assertFalse(overlaps(a, c))
        self.assertTrue(overlaps(a, d))


if __name__ == "__main__":
    unittest.main()