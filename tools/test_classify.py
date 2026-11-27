"""Lane C of the 2026-11-26 pass: the Agent-call classifier (word boundaries, code before lookup and browser), the risk-floor
words in Python, and replay through the live router's gate. Run: python3 tools/test_classify.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import consumption  # noqa: E402


class Classify(unittest.TestCase):
    def c(self, prompt, t='general-purpose'):
        return consumption.classify(t, prompt)

    def test_code_comes_before_lookup(self):
        self.assertEqual(self.c('What is the cause of the failing build on CI? Fix it, then run npm test and report.'), 'code-change')
        self.assertEqual(self.c('What is the default value of retries? Then implement a retry wrapper.'), 'code-change')

    def test_code_comes_before_browser(self):
        self.assertEqual(self.c('Fix the login bug: navigate to localhost:3000, click sign in, verify the dashboard loads.'), 'code-change')

    def test_word_boundaries(self):
        self.assertEqual(self.c('Research the prefix cache behaviour and write up findings'), 'research-synthesis')   # 'fix' is not in 'prefix'
        self.assertEqual(self.c('Open the changelog in the browser and summarize the last release'), 'research-synthesis')   # 'log in' is not in 'changelog in': one browser word, not two
        self.assertEqual(self.c('Research how debugging works in the runtime and write up a report'), 'research-synthesis')   # 'bug' is not in 'debugging'

    def test_a_local_question_is_not_a_web_lookup(self):
        self.assertEqual(self.c('Find out which version of react we use in apps/web and upgrade it'), 'code-change')
        self.assertEqual(self.c('what is the latest version of our own package in this monorepo'), 'other')
        self.assertEqual(self.c('what is the default value set in setup.sh'), 'other')

    def test_lookup_phrases_added(self):
        self.assertEqual(self.c('Check the Node docs for the minimum supported version of fetch'), 'fact-lookup')
        self.assertEqual(self.c('Which release added streaming to the SDK?'), 'fact-lookup')
        self.assertEqual(self.c('When was Python 3.13 released?'), 'fact-lookup')

    def test_a_single_test_is_a_code_change(self):
        self.assertEqual(self.c('Write a unit test for parseDate'), 'code-change')

    def test_the_old_cases_still_hold(self):
        c = self.c
        self.assertEqual(c('x', 'Web Researcher'), 'fact-lookup')
        self.assertEqual(c('find the parser', 'Explore'), 'code-explore')
        self.assertEqual(c('anything', 'browser-tester'), 'browser-flow')
        self.assertEqual(c('x', 'Code Reviewer'), 'code-review')
        self.assertEqual(c('open http://x, click sign in, report pass/fail per item'), 'browser-flow')
        self.assertEqual(c('what is the default value of X'), 'fact-lookup')
        self.assertEqual(c('research the landscape and write a report'), 'research-synthesis')
        self.assertEqual(c('run python3 -m pytest cart and report the failures with their assertion messages'), 'other')
        self.assertEqual(c('compare the two parsers and fix the bug'), 'code-change')
        self.assertEqual(c('fix the failing test'), 'code-change')
        self.assertEqual(c('use the Agent tool to launch an Explore subagent: what is the default value of X'), 'other')
        self.assertEqual(c('what is the cause of this crash in parser.c?'), 'other')
        self.assertEqual(c('hello'), 'other')


class Floor(unittest.TestCase):
    def test_floor_word(self):
        self.assertEqual(consumption.floor_word('fix the payments migration, run pytest', 'repo_fix'), 'payment')
        self.assertIsNone(consumption.floor_word('the author fixed it; run the tests', 'repo_fix'))      # 'auth' is not in 'author'
        self.assertIsNone(consumption.floor_word('drop table users', 'web_research'))                    # not a floored family
        self.assertEqual(consumption.floor_word('sign in and click the deploy button', 'browser_flow'), 'deploy')
        self.assertIn('repo_fix', consumption.FLOORED)


if __name__ == '__main__':
    unittest.main()
