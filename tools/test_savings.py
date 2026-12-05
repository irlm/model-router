"""tools/savings.py: the months against the first one, kept after the transcripts are gone; the open saving beside its peak."""
import collections
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import savings  # noqa: E402

FABLE, HAIKU = 'claude-fable-5-1', 'claude-haiku-5-5'


def scan(rows):
    """A usage_scan result: rows of (month, model, msgs, output tokens), priced at the catalog's output rate."""
    s = {'tok': collections.defaultdict(collections.Counter), 'cost': collections.Counter(), 'msgs': collections.Counter()}
    for month, model, msgs, out in rows:
        key = ('interactive', 'main', month, model)
        s['tok'][key]['output_tokens'] += out
        s['msgs'][key] += msgs
        s['cost'][key] += out * savings.price.rates(savings.price.model_entry(model))['out']
    return s


class Months(unittest.TestCase):
    def record(self, home, rows, day):
        with mock.patch.object(savings.claude_home, 'config_dir', return_value=Path(home)), \
                mock.patch.object(savings.usage_scan, 'scan', return_value=scan(rows)):
            return savings.refresh(today=day)

    def test_the_same_tokens_at_the_first_months_price_and_a_month_outlives_its_transcripts(self):
        with tempfile.TemporaryDirectory() as home:
            d = self.record(home, [('2026-09', FABLE, 300, 1_000_000), ('2026-10', HAIKU, 300, 2_000_000)], '2026-10-31')
            s = savings.summary(d, today='2026-10-31')
            self.assertEqual(s['baseline'], '2026-09')
            fable_out = savings.price.rates(savings.price.model_entry(FABLE))['out'] * 1e6
            haiku_out = savings.price.rates(savings.price.model_entry(HAIKU))['out'] * 1e6
            oct_row = s['months'][1]
            self.assertAlmostEqual(oct_row['at_baseline'], 2 * fable_out, places=2)        # twice the tokens: volume is not a saving
            self.assertAlmostEqual(oct_row['saved'], 2 * (fable_out - haiku_out), places=2)
            self.assertAlmostEqual(s['saved_total'], oct_row['saved'], places=2)
            self.assertIsNone(s['months'][0]['saved'])                                     # the baseline is not compared with itself
            # the next day the September transcripts are gone (Claude Code deleted them): its record stays, the baseline with it
            d = self.record(home, [('2026-10', HAIKU, 300, 2_000_000), ('2026-11', HAIKU, 10, 1000)], '2026-11-01')
            s = savings.summary(d, today='2026-11-01')
            self.assertEqual([r['month'] for r in s['months']], ['2026-09', '2026-10', '2026-11'])
            self.assertTrue(s['months'][2]['partial'])

    def test_a_month_of_a_few_messages_is_not_the_baseline_and_one_scan_a_day(self):
        with tempfile.TemporaryDirectory() as home:
            d = self.record(home, [('2026-08', HAIKU, 5, 1000), ('2026-09', FABLE, 300, 1000)], '2026-09-30')
            self.assertEqual(savings.summary(d)['baseline'], '2026-09')
            with mock.patch.object(savings.claude_home, 'config_dir', return_value=Path(home)), \
                    mock.patch.object(savings.usage_scan, 'scan', side_effect=AssertionError('scanned twice in a day')):
                savings.refresh(today='2026-09-30')

    def test_the_open_saving_keeps_its_peak(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.object(savings.claude_home, 'config_dir', return_value=Path(home)):
            self.record(home, [('2026-09', FABLE, 300, 1000)], '2026-12-05')
            savings.record_open(900, 1400, today='2026-10-12')
            savings.record_open(300, 800, today='2026-11-12')
            savings.record_open(120, 700, today='2026-12-05')
            d = savings.record_open(87, 722, today='2026-12-05')      # the day's last reading replaces its first
            s = savings.summary(d, today='2026-12-05')
            self.assertEqual((s['open']['now'], s['open']['peak'], s['open']['peak_at']), (87, 900, '2026-10-12'))
            self.assertEqual(len(d['open']), 3)
            self.assertIn('the most it has been: $900 on 2026-10-12', s['lines'][-1])


if __name__ == '__main__':
    unittest.main()
