"""Lane B of the 2026-11-26 pass: the catalog's rates reach the widget by exact id; one alias resolver; the tier saving per
Fable id. Run: python3 tools/test_prices.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import status  # noqa: E402
import price  # noqa: E402

HERE = Path(__file__).resolve().parent.parent
CAT = price.catalog(HERE / 'catalog/models.json')


class CatalogPrices(unittest.TestCase):
    def test_catalog_prices_exported_by_exact_id(self):
        p = status.catalog_prices(CAT)
        self.assertEqual(p['claude-opus-5']['in'], 5.0)
        self.assertEqual(p['claude-opus-5']['out'], 25.0)
        self.assertEqual(p['claude-haiku-4-5-20251001']['out'], 5.0)
        self.assertEqual(p['claude-fable-5']['read'], 1.0)
        self.assertEqual(p['claude-fable-5-2']['write_1h'], 16.0)
        self.assertAlmostEqual(p['claude-fable-5-2']['write_5m'], 10.0)
        self.assertNotIn('openai:gpt-6-luna', p)   # Anthropic ids only: the widget prices Claude Code sessions

    def test_unverified_cache_read_falls_back_to_the_published_rule(self):
        p = status.catalog_prices(CAT)
        self.assertAlmostEqual(p['claude-haiku-5-5']['read'], 0.01)   # cache_read null in the catalog: in * 0.1






class AliasAndTier(unittest.TestCase):
    def test_model_id_resolves_an_alias_and_keeps_an_id(self):
        import decide
        self.assertEqual(decide.model_id('fable'), 'claude-fable-5-1')
        self.assertEqual(decide.model_id('haiku'), 'claude-haiku-5-5')
        self.assertEqual(decide.model_id('claude-fable-5-2'), 'claude-fable-5-2')
        self.assertEqual(decide.model_id('inherit'), 'inherit')

    def test_tier_saving_is_priced_per_fable_id(self):
        lo, hi = status.tier_saving('claude-fable-5-1', CAT)
        self.assertAlmostEqual(lo, 0.60, 3)
        self.assertAlmostEqual(hi, 0.63, 3)
        lo, hi = status.tier_saving('claude-fable-5-2', CAT)
        self.assertAlmostEqual(lo, 0.50, 3)
        self.assertAlmostEqual(hi, 0.5375, 3)

    def test_tier_suggestion_on_fable_5_2(self):
        from test_status import usage
        rows = [{'model': 'claude-fable-5-2', 'effort': 'low', 'cost': 100.0, 'msgs': 10}]
        out = {g['id']: g for g in status.suggest(usage(rows=rows), {})}
        self.assertEqual(out['tier']['saving'], [50.0, 53.75])
        self.assertIn('Fable 5.2', out['tier']['basis'])


class SharedHelpers(unittest.TestCase):
    def test_regress_and_ledger_use_status_helpers(self):
        import regress
        import ledger
        for name in ('variant_of', 'binom_tail', 'claude_version', 'ID_FOR'):
            self.assertFalse(hasattr(regress, name), f'regress.py keeps its own {name}')
        self.assertIs(regress.status.variant_of, status.variant_of)
        self.assertIs(ledger.claude_version, status.claude_version)
        self.assertEqual(status.variant_of(['the test runner in the loop (KUnit)']), 'kunit')


if __name__ == '__main__':
    unittest.main()
