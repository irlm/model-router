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
        self.assertEqual(self.c('what is the latest version of the router in apps/web'), 'other')   # a path after 'in apps' is a code question (the phrase must not end in '/')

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






class Replay(unittest.TestCase):
    TOK = {'input_tokens': 10000, 'output_tokens': 1000, 'cache_read_input_tokens': 0, 'cache_creation_input_tokens': 0}
    ROUTING = {'families': {'repo_fix': {'default': {'model': 'haiku', 'effort': 'low'}}}}

    def call(self, prompt, **kw):
        c = {'window': 'cur', 'class': 'code-change', 'model': 'claude-opus-5-5', 'cost': 1.0, 'tok': self.TOK, 'prompt_text': prompt, 'project': 'p'}
        c.update(kw)
        return c

    def run_replay(self, calls, **kw):
        import replay
        return replay.replay({'days': 30, 'since': '2026-10-02', 'subagents': {'calls': calls}}, self.ROUTING, **kw)

    def test_a_floored_call_is_held_not_moved(self):
        r = self.run_replay([self.call('fix the payments migration, run pytest'), self.call('fix the parser, run pytest')])
        row = r['rows'][0]
        self.assertEqual((row['calls'], row['moved'], row['held']), (2, 1, 1))
        import status
        self.assertAlmostEqual(r['saved'], round(1.0 - status.price_tokens(self.TOK, 'claude-haiku-5-5'), 2), 2)   # one call moved, the held one at its own cost
        self.assertIn('held', replay_text(r))

    def test_a_regressed_family_moves_nothing(self):
        fams = [{'name': 'repo_fix', 'last_check': {'verdict': 'REGRESSED'}}]
        r = self.run_replay([self.call('fix the parser, run pytest'), self.call('fix the lexer, run pytest')], families=fams)
        self.assertEqual((r['rows'][0]['moved'], r['rows'][0]['held']), (0, 2))
        self.assertEqual(r['saved'], 0.0)

    def test_a_call_that_asked_for_the_cheap_model_is_not_moved(self):
        r = self.run_replay([self.call('fix the parser, run pytest', model_asked='haiku', model='claude-haiku-5-5', cost=0.01)])
        self.assertEqual(r['rows'][0]['moved'], 0)
        self.assertEqual(r['saved'], 0.0)

    def test_an_override_prices_the_call_at_its_model(self):
        import status
        ovr = {'p': {'code-change': {'model': 'opus', 'effort': 'low'}}}
        r = self.run_replay([self.call('fix the parser, run pytest')], ovr=ovr)
        self.assertEqual(r['rows'][0]['moved'], 0)   # it ran on opus and the override says opus
        self.assertAlmostEqual(r['rows'][0]['under'], round(status.price_tokens(self.TOK, 'claude-opus-5-5'), 2), 2)

    def test_an_override_above_the_asked_model_moves_the_call_up(self):
        import status
        ovr = {'p': {'code-change': {'model': 'opus', 'effort': 'low'}}}
        r = self.run_replay([self.call('fix the parser, run pytest', model_asked='haiku', model='claude-haiku-5-5', cost=0.01)], ovr=ovr)
        self.assertEqual(r['rows'][0]['moved'], 1)                                           # the live router sends it to the override's opus, up
        self.assertAlmostEqual(r['rows'][0]['under'], round(status.price_tokens(self.TOK, 'claude-opus-5-5'), 2), 2)
        self.assertLess(r['saved'], 0)                                                       # an override that costs more shows as a negative saving

    def test_moved_compares_tiers_not_ids(self):
        r = self.run_replay([self.call('fix the parser, run pytest', model='claude-haiku-4-5-20251001', cost=0.05)])
        self.assertEqual(r['rows'][0]['moved'], 0)   # an older haiku is the decided tier, not another model


def replay_text(r):
    import replay
    return replay.text(r, 'x')


if __name__ == '__main__':
    unittest.main()
