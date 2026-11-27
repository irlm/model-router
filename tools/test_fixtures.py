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


if __name__ == '__main__':
    unittest.main()
