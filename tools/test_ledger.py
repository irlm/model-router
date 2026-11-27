"""tools/ledger.py: this machine's monthly entry, written under ~/.claude/model-router, never into the repo."""
import contextlib
import datetime
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402

USAGE = {'days': 30, 'since': '2026-10-27',
         'main': {'rows': [{'model': 'claude-fable-5-1', 'effort': 'high', 'msgs': 10, 'cost': 12.5, 'out_cost': 4.0, 'input_tokens': 1, 'output_tokens': 2, 'cache_read_input_tokens': 3, 'cache_creation_input_tokens': 4}],
                  'total': 12.5, 'out_cost': 4.0},
         'subagents': {'calls': [{'ts': '2026-11-01T00:00:00Z'}], 'total': 0.25, 'by_class': {'other': {'n': 1, 'cost': 0.25, 'types': {'general-purpose': 1}, 'unpriced': 0}}},
         'previous': {'since': '2026-09-27', 'main_total': 1.0, 'subagents_total': 0.0}}


class Entry(unittest.TestCase):
    def test_the_entry_lands_in_the_private_state_dir_not_the_checkout(self):
        today = datetime.date.today().isoformat()
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as repo, \
                mock.patch.object(ledger.claude_home, 'config_dir', return_value=Path(home)), mock.patch.object(ledger, 'HERE', Path(repo)), \
                mock.patch.object(ledger, 'run_scan', return_value='files 1\n'), mock.patch.object(ledger.consumption, 'collect', return_value=USAGE), \
                mock.patch.object(ledger, 'claude_version', return_value='2.1.331'):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                ledger.main([])
            entry = Path(home) / 'model-router' / 'ledger' / f'usage-{today}.md'
            self.assertTrue(entry.is_file())
            self.assertFalse((Path(repo) / 'ledger').exists())                   # nothing in the checkout: the repo is public
            md = entry.read_text(encoding='utf-8')
            self.assertIn(f'# Usage ledger, {today}', md)
            self.assertIn('files 1', md)
            self.assertIn('consumption, last 30 days', md)
            self.assertIn(str(entry), out.getvalue())

    def test_there_is_no_commit_option_any_more(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            ledger.main(['--commit'])


if __name__ == '__main__':
    unittest.main()
