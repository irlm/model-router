"""Lane F of the 2026-11-26 pass: recorded transcripts through the consumption scan, the dedup of a streamed message, the small
tools. Run: python3 tools/test_fixtures.py"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import consumption  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'projects'


class RecordedTranscripts(unittest.TestCase):
    """tools/fixtures/projects holds a session recorded on 2026-11-26 (tools/make_fixture.py: the shape kept, every text replaced),
    with four parallel Agent calls and their four subagent files."""

    def collect(self):
        with mock.patch.object(consumption, 'ROOT', FIXTURES), mock.patch.object(consumption, 'BENCH', ()):
            return consumption.collect(days=10000)

    def test_every_agent_call_is_matched_to_its_subagent_and_priced(self):
        u = self.collect()
        calls = u['subagents']['calls']
        self.assertEqual(len(calls), 4)
        for c in calls:
            self.assertIsNotNone(c['agent'], c['description'])
            self.assertIsNotNone(c['cost'])
            self.assertGreater(c['msgs'], 1)                       # the subagent's own requests, each re-reading the prefix
            self.assertRegex(c['ts'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d')   # the full timestamp (D1), not the minute
        self.assertEqual(u['subagents']['by_class']['other']['unpriced'] if 'other' in u['subagents']['by_class'] else 0, 0)

    def test_the_main_session_rows_and_the_subagents_are_priced_apart(self):
        u = self.collect()
        self.assertGreater(u['main']['total'], 0)
        self.assertGreater(u['subagents']['total'], 0)
        self.assertEqual(u['subagents']['total'], round(sum(c['cost'] for c in u['subagents']['calls']), 2))


class StreamedMessage(unittest.TestCase):
    def test_a_message_whose_rows_carry_rising_output_counts_is_counted_once_at_its_last(self):
        import datetime, json, tempfile
        now = datetime.datetime.now(datetime.timezone.utc)
        ts = now.isoformat().replace('+00:00', 'Z')
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d) / '-Users-me-proj'; proj.mkdir()
            rows = [{'type': 'assistant', 'timestamp': ts, 'message': {'id': 'msg_1', 'model': 'claude-sonnet-5-5', 'role': 'assistant', 'content': [],
                     'usage': {'input_tokens': 1000, 'output_tokens': o, 'cache_read_input_tokens': 2000, 'cache_creation_input_tokens': 0}}} for o in (10, 50, 120)]
            (proj / 's1.jsonl').write_text('\n'.join(json.dumps(r) for r in rows) + '\n')
            with mock.patch.object(consumption, 'ROOT', Path(d)), mock.patch.object(consumption, 'BENCH', ()):
                u = consumption.collect(days=30, now=now)
        row = u['main']['rows'][0]
        self.assertEqual((row['msgs'], row['input_tokens'], row['output_tokens'], row['cache_read_input_tokens']), (1, 1000, 120, 2000))
        self.assertAlmostEqual(u['main']['total'], round((1000 * 2 + 120 * 10 + 2000 * 0.1) / 1e6, 2), 2)


class SmallTools(unittest.TestCase):
    def test_a_release_candidate_is_not_newer_than_its_release(self):
        import upgrade
        self.assertFalse(upgrade.newer('0.32.0-rc1', '0.32.0'))
        self.assertTrue(upgrade.newer('0.32.0', '0.32.0-rc1'))
        self.assertTrue(upgrade.newer('0.33.0', '0.32.0'))
        self.assertFalse(upgrade.newer('0.32.0', '0.32.0'))
        self.assertTrue(upgrade.newer('0.32.0', None))

    def test_the_newest_regress_entry_is_by_date_and_run_not_by_glob_order(self):
        import update
        names = ['regress-2026-11-21-claude-2.1.330.md', 'regress-2026-11-20-claude-2.1.329.md', 'regress-2026-11-21-claude-2.1.330-r2.md', 'regress-2026-11-17-claude-2.1.327-r2.md']
        for order in (names, names[::-1], names[1:] + names[:1]):
            self.assertEqual(update.newest_regress([Path(n) for n in order]).name, 'regress-2026-11-21-claude-2.1.330-r2.md')

    def test_usage_scan_labels_an_unpriced_model_and_counts_a_message_once(self):
        import datetime, json, tempfile
        import usage_scan
        ts = datetime.datetime(2026, 11, 2, 10, 0, tzinfo=datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d) / '-Users-me-proj'; proj.mkdir()
            usage = {'input_tokens': 1000, 'output_tokens': 10, 'cache_read_input_tokens': 0, 'cache_creation_input_tokens': 0}
            rows = [{'type': 'assistant', 'timestamp': ts, 'message': {'id': 'm1', 'model': 'claude-unknown-9', 'content': [], 'usage': usage}},
                    {'type': 'assistant', 'timestamp': ts, 'message': {'id': 'm1', 'model': 'claude-unknown-9', 'content': [], 'usage': usage}},
                    {'type': 'assistant', 'timestamp': ts, 'message': {'id': 'm2', 'model': 'claude-haiku-5-5', 'content': [], 'usage': usage}}]
            (proj / 's.jsonl').write_text('\n'.join(json.dumps(r) for r in rows) + '\n')
            s = usage_scan.scan(Path(d), ())
        keys = {k[3]: k for k in s['tok']}
        self.assertIn('claude-unknown-9 (no price)', keys)
        self.assertEqual(s['msgs'][keys['claude-unknown-9 (no price)']], 1)
        self.assertEqual(s['tok'][keys['claude-unknown-9 (no price)']]['input_tokens'], 1000)
        self.assertEqual(s['cost'][keys['claude-unknown-9 (no price)']], 0)
        self.assertGreater(s['cost'][keys['claude-haiku-5-5']], 0)


if __name__ == '__main__':
    unittest.main()
