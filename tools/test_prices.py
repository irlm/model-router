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


if __name__ == '__main__':
    unittest.main()
