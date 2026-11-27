"""Lane D of the 2026-11-26 pass: the numbers the pane shows. Timestamps kept whole, an effort change measured per message,
unmatched calls counted apart, the escalation rung's own rule. Run: python3 tools/test_numbers.py"""
import os
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import consumption  # noqa: E402
import changes  # noqa: E402
import status  # noqa: E402


class Timestamps(unittest.TestCase):
    @unittest.skipUnless(hasattr(time, 'tzset'), 'no tzset on this platform')
    def test_a_trimmed_timestamp_is_utc_not_local(self):
        before = os.environ.get('TZ')
        os.environ['TZ'] = 'America/New_York'
        time.tzset()
        try:
            self.assertEqual(consumption.local_day('2026-11-21T02:30:15.000Z'), '2026-11-20')
            self.assertEqual(consumption.local_day('2026-11-21T02:30'), '2026-11-20')   # the minute-trimmed form a call carried: UTC, as the Z form
        finally:
            if before is None:
                del os.environ['TZ']
            else:
                os.environ['TZ'] = before
            time.tzset()

    def test_ts_key_orders_a_change_minute_against_rows_in_it(self):
        self.assertEqual(consumption.ts_key('2026-11-21T10:15Z'), '2026-11-21T10:15:00')
        self.assertEqual(consumption.ts_key('2026-11-21T10:15:30.000Z'), '2026-11-21T10:15:30')
        self.assertEqual(consumption.ts_key('2026-11-21T10:15'), '2026-11-21T10:15:00')
        change = consumption.ts_key('2026-11-21T10:15:00Z')
        self.assertGreaterEqual(consumption.ts_key('2026-11-21T10:15:30.000Z'), change)   # a main row in the change minute is after it
        self.assertGreaterEqual(consumption.ts_key('2026-11-21T10:15:10.000Z'), change)   # so is a call in it
        self.assertLess(consumption.ts_key('2026-11-21T10:14:59.000Z'), change)

    def test_a_change_is_recorded_to_the_second(self):
        with mock.patch.object(changes, 'LOG', Path(__file__).resolve().parent / '__pycache__' / 'changes-test.jsonl') as log:
            if log.exists():
                log.unlink()
            e = changes.add('mark', 'effort low')
            self.assertRegex(e['at'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
            log.unlink()


if __name__ == '__main__':
    unittest.main()
