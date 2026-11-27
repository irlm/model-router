"""Apply (or revert) routing.json to the Claude Code agent files.

For each file named in routing.json["agents"], set `model:` and `effort:` in
the YAML frontmatter and, when the entry has an `instruction`, a marked
paragraph right after the frontmatter. Nothing else in the file is touched.
A file is found by its name at the top of the agents folder or in any folder
under it (Claude Code reads those too), and written where it is.
A file you do not have is absent and skipped, unless the repository ships it
as a template in agents/ (web-researcher.md): then it is installed first.
`--revert` removes the two keys and the paragraph (no agent file had either
key before routing v1, verified 2026-10-30 over 184 files). A file that is not
an agent file as Claude Code reads it (no frontmatter, an unterminated one, not
UTF-8) is skipped and named; the rest are written; the exit code is 1 then.

Usage: python3 apply_agents.py [--agents-dir ~/.claude/agents] [--revert] [--dry-run]
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'tools'))
import agent_files  # noqa: E402
import agent_sources  # noqa: E402
import claude_home  # noqa: E402
import changes  # noqa: E402
TEMPLATES = HERE / 'agents'   # agent files the repository ships, installed when missing
KEYS = ('model:', 'effort:')
MARK = '<!-- model-router -->'


def rewrite(text, model, effort, revert, instruction=None):
    lines = text.lstrip('\ufeff').split('\n')   # a BOM (a Windows editor's) is not part of the fence
    if lines[0] != '---':
        raise ValueError('no frontmatter')
    if '---' not in lines[1:]:
        raise ValueError('unterminated frontmatter')
    end = lines.index('---', 1)
    front = [l for l in lines[1:end] if not l.startswith(KEYS)]
    body = lines[end + 1:]
    for i, l in enumerate(body):  # drop an earlier instruction line and its blank line
        if l.startswith(MARK):
            del body[i:i + 2 if i + 1 < len(body) and body[i + 1] == '' else i + 1]
            break
    if not revert:
        front += [f'model: {model}', f'effort: {effort}']
        if instruction:
            lead = 0
            while lead < len(body) and body[lead] == '':
                lead += 1
            body = body[:lead] + [f'{MARK} **Routing rule (model-router, ROUTING.md):** {instruction}', ''] + body[lead:]
    return '\n'.join(['---', *front, '---', *body])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--agents-dir', type=Path, default=claude_home.agents_dir())
    ap.add_argument('--routing', type=Path, default=HERE / 'routing.json')
    ap.add_argument('--revert', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args(argv)
    agents = json.loads(args.routing.read_text(encoding='utf-8'))['agents']
    done = []
    absent = []
    skipped = []
    for name, route in agents.items():
        path = agent_files.locate(args.agents_dir, name)   # at the top of the folder, or in a folder under it
        install = False
        if path is not None:
            try:
                before = path.read_text(encoding='utf-8')
            except (OSError, UnicodeDecodeError) as e:
                skipped.append(name); print(f'skipped {name}: {e}')
                continue
        elif args.revert or not (TEMPLATES / name).exists():
            absent.append(name)
            continue
        else:
            path = args.agents_dir / name
            before = (TEMPLATES / name).read_text(encoding='utf-8')
            install = True
        try:
            after = rewrite(before, route['model'], route['effort'], args.revert, route.get('instruction'))
        except ValueError as e:   # a file that is not an agent file as Claude Code reads it: say so, go on with the rest
            skipped.append(name); print(f'skipped {name}: {e}')
            continue
        if install:
            state = 'would install' if args.dry_run else 'installed'
        else:
            state = 'unchanged' if after == before else ('would change' if args.dry_run else 'changed')
        if not args.dry_run and (install or after != before):
            args.agents_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(after, encoding='utf-8')
            agent_sources.note_written(path)   # a pinned file: this write is ours, not a change to flag
            done.append(name)
        print(f"{state:13} {name}: {'removed' if args.revert else route['model'] + ' / ' + route['effort']} ({route['family']})")
    if absent:
        print(f"skipped {len(absent)} agent file(s) not on this machine: {', '.join(absent)}")
    if done:
        # The change log: from now on the widget counts what the transcripts save (tools/changes.py).
        e = changes.add('revert' if args.revert else 'apply', 'agents: ' + ', '.join(done))
        print(f"change recorded at {e['at']}: the pane counts the saving from here")
    return 1 if skipped else 0


if __name__ == '__main__':
    sys.exit(main())
