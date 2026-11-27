"""Lane E of the 2026-11-26 pass: the environment that defeats the routing (doctor lines), apply_agents on a bad file.
Run: python3 tools/test_env.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import status  # noqa: E402


class EnvAdvice(unittest.TestCase):
    def test_each_overriding_variable_gets_one_line_naming_it(self):
        for var in ('CLAUDE_CODE_SUBAGENT_MODEL_FORCE', 'CLAUDE_CODE_EFFORT_LEVEL', 'CLAUDE_CODE_SUBAGENT_EFFORT'):
            lines = status.env_advice({var: 'low' if 'EFFORT' in var else '1'}, {})
            self.assertEqual(len(lines), 1, var)
            self.assertIn(var, lines[0])

    def test_a_permission_rule_on_the_agent_model_is_named(self):
        lines = status.env_advice({}, {'permissions': {'deny': ['Agent(model:opus)', 'Bash(rm -rf *)']}})
        self.assertEqual(len(lines), 1)
        self.assertIn('Agent(model:opus)', lines[0])

    def test_nothing_set_says_nothing(self):
        self.assertEqual(status.env_advice({'CLAUDE_CODE_SUBAGENT_MODEL': 'haiku', 'HOME': '/x'}, {'permissions': {'allow': ['Agent(model:*)']}}), [])


if __name__ == '__main__':
    unittest.main()
