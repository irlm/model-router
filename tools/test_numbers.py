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


class EffortChange(unittest.TestCase):
    def test_an_effort_change_on_the_same_model_is_measured_per_message(self):
        # xhigh to low on Opus: the same model on both sides, so same-work (the after tokens at the before model) is the
        # after cost itself and reads 0 by construction; what changed is the token count, which the per-message delta keeps.
        tok_b = {'input_tokens': 3_000_000, 'output_tokens': 0, 'cache_read_input_tokens': 0, 'cache_creation_input_tokens': 0}   # $12 on Opus
        tok_a = {'input_tokens': 2_250_000, 'output_tokens': 0, 'cache_read_input_tokens': 0, 'cache_creation_input_tokens': 0}   # $9
        seg = lambda tok, total, eff: {'main_msgs': 100, 'main_total': total, 'main_rows': [{'model': 'claude-opus-5-5', 'effort': eff, 'msgs': 100, 'cost': total, 'tok': tok}]}
        events = [{'at': '2026-11-01T10:00Z', 'kind': 'mark', 'detail': 'effort low'}]
        r = status.realized_savings({'subagents': {'calls': []}, 'segments': [seg(tok_b, 12.0, 'xhigh'), seg(tok_a, 9.0, 'low')]}, events, [])
        main = r['latest']['main']
        self.assertAlmostEqual(main['saved'], 3.0, 2)
        self.assertEqual(main['basis'], 'per-message')
        self.assertFalse(main['same_work'])

    def test_a_model_change_keeps_same_work(self):
        tok = {'input_tokens': 1_000_000, 'output_tokens': 0, 'cache_read_input_tokens': 0, 'cache_creation_input_tokens': 0}
        seg = lambda model, total: {'main_msgs': 100, 'main_total': total, 'main_rows': [{'model': model, 'effort': 'low', 'msgs': 100, 'cost': total, 'tok': tok}]}
        events = [{'at': '2026-11-01T10:00Z', 'kind': 'mark', 'detail': 'opus'}]
        r = status.realized_savings({'subagents': {'calls': []}, 'segments': [seg('claude-fable-5-1', 10.0), seg('claude-opus-5-5', 4.0)]}, events, [])
        main = r['latest']['main']
        self.assertEqual(main['basis'], 'same-work')
        self.assertAlmostEqual(main['saved'], 10.0 - 4.0, 2)   # the after tokens at Fable's rate ($10) minus what they cost ($4)


class UnmatchedCalls(unittest.TestCase):
    def test_a_call_with_no_matched_agent_is_counted_apart(self):
        calls = {f'c{i}': {'window': 'cur', 'class': 'fact-lookup', 'type': 'general-purpose', 'model': 'claude-opus-5-5', 'cost': 1.0, 'ts': '2026-11-02T10:00:00.000Z'} for i in range(3)}
        calls['u1'] = {'window': 'cur', 'class': 'fact-lookup', 'type': 'general-purpose', 'model': None, 'cost': None, 'ts': '2026-11-02T11:00:00.000Z'}
        calls['u2'] = {'window': 'cur', 'class': 'fact-lookup', 'type': 'Web Researcher', 'model': None, 'cost': None, 'ts': '2026-11-02T12:00:00.000Z'}
        bc = consumption.by_class_of(calls)['fact-lookup']
        self.assertEqual((bc['n'], bc['unpriced']), (3, 2))                 # n is the priced calls: an unmatched call has no cost to add or subtract
        self.assertEqual(bc['types'], {'general-purpose': 3})               # the unmatched ones are not in the type counts either
        self.assertEqual(bc['type_cost'], {'general-purpose': 3.0})
        self.assertEqual(bc['cost'], 3.0)

    def test_the_lookup_saving_is_on_the_calls_it_would_move(self):
        from test_status import usage
        fl = {'n': 3, 'cost': 2.02, 'types': {'general-purpose': 2, 'Web Researcher': 1}, 'type_cost': {'general-purpose': 2.0, 'Web Researcher': 0.02},
              'models': {'claude-opus-5-5': {'n': 2, 'cost': 2.0}, 'claude-haiku-5-5': {'n': 1, 'cost': 0.02}}, 'last': '2026-11-02T10:00', 'unpriced': 0}
        out = {g['id']: g for g in status.suggest(usage({'fact-lookup': fl}), {})}
        self.assertEqual(out['lookups']['stake'], 2.0)                                       # the Web Researcher call is already routed: not at stake
        self.assertAlmostEqual(out['lookups']['saving'][1], 2.0 - 2 * status.WEB_RESEARCHER_COST, 2)
        self.assertIn('($2.00,', out['lookups']['title'])


class EscalationRung(unittest.TestCase):
    def cell(self, n, s, cps):
        return {'n': n, 'success': s, 'not_model': 0, 'cost_per_success': cps}

    def family(self, default, cells, step_up=None):
        return {'default': {'model': default, 'effort': 'low'}, 'requires': [], 'step_up': step_up,
                'decided': {'evidence': cells}}

    def test_a_step_up_without_its_twenty_trials_falls_through_to_the_evidence(self):
        cells = {'claude-haiku-5-5 low': self.cell(100, 99, 0.005), 'claude-sonnet-5-5 low': self.cell(12, 12, 0.1), 'claude-opus-5-5 low': self.cell(40, 40, 0.2)}
        rf = self.family('haiku', cells, step_up={'model': 'sonnet', 'effort': 'low', 'cost_per_success': 0.1})
        rung = status.escalation_rung(rf)
        self.assertEqual((rung['model'], rung['model_id'], rung['effort']), ('opus', 'claude-opus-5-5', 'low'))   # sonnet has 12 trials: the evidence rule picks the next cheapest with twenty

    def test_a_step_up_with_its_trials_is_kept(self):
        cells = {'claude-haiku-5-5 low': self.cell(100, 99, 0.005), 'claude-sonnet-5-5 low': self.cell(26, 26, 0.1)}
        rf = self.family('haiku', cells, step_up={'model': 'sonnet', 'effort': 'low', 'cost_per_success': 0.1})
        self.assertEqual(status.escalation_rung(rf)['model'], 'sonnet')

    def test_a_rung_is_a_stronger_model(self):
        cells = {'claude-sonnet-5-5 low': self.cell(30, 30, 0.1), 'claude-haiku-5-5 low': self.cell(40, 40, 0.005)}
        self.assertIsNone(status.escalation_rung(self.family('sonnet', cells)))   # haiku clears the rate but is not an escalation

    def test_the_rung_names_the_alias_the_widget_spawns_with_and_the_catalog_id(self):
        cells = {'claude-haiku-5-5 low': self.cell(100, 99, 0.005), 'claude-sonnet-5-5 low': self.cell(26, 26, 0.1)}
        rung = status.escalation_rung(self.family('haiku', cells))
        self.assertEqual((rung['model'], rung['model_id']), ('sonnet', 'claude-sonnet-5-5'))

    def test_todays_routing_keeps_its_rungs(self):
        import json
        r = json.load(open(Path(__file__).resolve().parent.parent / 'routing.json'))
        rungs = {f: (lambda x: x and x['model_id'])(status.escalation_rung(rf)) for f, rf in r['families'].items()}
        self.assertEqual({f for f, m in rungs.items() if m == 'claude-sonnet-5-5'}, {'find_feature', 'fix_bug', 'write_tests', 'repo_fix', 'web_research'})
        self.assertIsNone(rungs['browser_flow']); self.assertIsNone(rungs['research_synthesis'])


if __name__ == '__main__':
    unittest.main()
