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

    def test_another_hook_on_the_agent_call_is_named_a_catch_all_is_not(self):
        hooks = {'PreToolUse': [{'matcher': 'Agent|Task', 'hooks': [{'type': 'command', 'command': 'python3 ~/.claude/hooks/route.py'}]},
                                {'matcher': '*', 'hooks': [{'type': 'command', 'command': 'log.sh'}]},
                                {'matcher': 'Bash', 'hooks': [{'type': 'command', 'command': 'guard.sh'}]}],
                 'SessionStart': [{'matcher': 'Agent', 'hooks': []}]}
        lines = status.env_advice({}, {'hooks': hooks})
        self.assertEqual(len(lines), 1)
        self.assertIn('Agent|Task: python3 ~/.claude/hooks/route.py', lines[0])
        self.assertNotIn('log.sh', lines[0])
        self.assertEqual(status.env_advice({}, {'hooks': {'PreToolUse': []}}), [])

    def test_nothing_set_says_nothing(self):
        self.assertEqual(status.env_advice({'CLAUDE_CODE_SUBAGENT_MODEL': 'haiku', 'HOME': '/x'}, {'permissions': {'allow': ['Agent(model:*)']}}), [])


class ApplyAgentsOnBadFiles(unittest.TestCase):
    def test_a_bom_is_stripped_an_unterminated_file_is_skipped_and_the_rest_are_written(self):
        import contextlib, io, json, tempfile
        from unittest import mock
        import apply_agents
        with tempfile.TemporaryDirectory() as d:
            agents = Path(d) / 'agents'; agents.mkdir()
            (agents / 'bom.md').write_text('\ufeff---\nname: Bom\ndescription: x\n---\n\nBody.\n', encoding='utf-8')
            (agents / 'broken.md').write_text('---\nname: Broken\ndescription: x\n\nno closing fence\n', encoding='utf-8')
            (agents / 'fine.md').write_text('---\nname: Fine\ndescription: x\n---\n\nBody.\n', encoding='utf-8')
            routing = Path(d) / 'routing.json'
            routing.write_text(json.dumps({'agents': {n: {'family': 'web_research', 'model': 'haiku', 'effort': 'low'} for n in ('bom.md', 'broken.md', 'fine.md')}}))
            out = io.StringIO()
            with mock.patch.object(apply_agents.changes, 'add', return_value={'at': 'now'}), mock.patch.object(apply_agents.agent_sources, 'note_written'), contextlib.redirect_stdout(out):
                rc = apply_agents.main(['--agents-dir', str(agents), '--routing', str(routing)])
            self.assertEqual(rc, 1)
            self.assertIn('skipped broken.md', out.getvalue())
            self.assertIn('model: haiku', (agents / 'fine.md').read_text(encoding='utf-8'))
            bom = (agents / 'bom.md').read_text(encoding='utf-8')
            self.assertTrue(bom.startswith('---\n'), 'the BOM is gone')
            self.assertIn('effort: low', bom)
            self.assertNotIn('model:', (agents / 'broken.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
