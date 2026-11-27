"""What this machine actually runs: scan the local Claude Code transcripts
(~/.claude/projects) and print subagent calls by type, project and month, plus
tokens and catalog-priced cost by model, split into interactive sessions and the
benchmark's own headless sessions. Catalog prices are API-equivalent; on a
subscription they measure rate-limit headroom, not a bill. A model the catalog
does not price is listed as '<model> (no price)' with its tokens and $0.

Usage: python3 tools/usage_scan.py [--projects]   (reads ~/.claude/projects, catalog/models.json)
"""
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'catalog'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bench/common'))
import price  # noqa: E402
import local  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_home  # noqa: E402
import consumption  # noqa: E402  (usage_delta: one message counted once, as the pane's scan counts it)

CAT = price.catalog(Path(__file__).resolve().parents[1] / 'catalog/models.json')
TOKENS = ('input_tokens', 'output_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens')


def scan(root, bench):
    """Every transcript under ROOT: tokens, cost and messages keyed (kind, file, month, model), the Agent calls by type,
    project and month, the file and bad-line counts. BENCH: project-name fragments of the benchmark's own sessions."""
    s = {'agent_calls': collections.Counter(), 'agent_by_proj': collections.Counter(), 'agent_by_month': collections.Counter(),
         'tok': collections.defaultdict(collections.Counter), 'cost': collections.Counter(), 'msgs': collections.Counter(), 'files': 0, 'bad': 0}
    seen = {}
    for f in root.glob('**/*.jsonl'):
        proj = f.relative_to(root).parts[0]
        kind = 'bench' if any(b in proj for b in bench) else 'interactive'
        sub = 'subagent-file' if 'subagents' in f.parts else 'main'
        s['files'] += 1
        for line in f.open(encoding='utf-8', errors='replace'):
            try:
                r = json.loads(line)
            except ValueError:
                s['bad'] += 1
                continue
            m = r.get('message') or {}
            ts = (r.get('timestamp') or '')[:7]
            if r.get('type') != 'assistant' or not isinstance(m.get('content'), list):
                continue
            mid, u, model = m.get('id'), m.get('usage') or {}, m.get('model') or '?'
            prev = seen.get(mid) if mid else None
            if u and model != '<synthetic>' and (prev is None or (u.get('output_tokens') or 0) > (prev.get('output_tokens') or 0)):
                if mid:
                    seen[mid] = u
                du = u if prev is None else consumption.usage_delta(u, prev)
                entry = price.model_entry(model, CAT)
                label = model if entry else model + ' (no price)'
                key = (kind, sub, ts, label)
                for k in TOKENS:
                    s['tok'][key][k] += du.get(k, 0) or 0
                s['msgs'][key] += prev is None
                s['cost'][key] += (price.price_usage(du, entry) or 0) if entry else 0
            for it in m['content']:
                if isinstance(it, dict) and it.get('type') == 'tool_use' and it.get('name') in ('Agent', 'Task'):
                    st = (it.get('input') or {}).get('subagent_type') or 'general-purpose'
                    s['agent_calls'][(kind, st)] += 1; s['agent_by_proj'][(kind, proj)] += 1; s['agent_by_month'][(kind, ts)] += 1
    return s


def report(s, projects=False):
    out = [f"files {s['files']} bad lines {s['bad']}", '', '== Agent tool calls by subagent_type (interactive sessions)']
    out += [f'{n:5d}  {st}' for (kind, st), n in s['agent_calls'].most_common() if kind == 'interactive']
    out.append(f"bench-session agent calls: {sum(n for (k, _), n in s['agent_calls'].items() if k == 'bench')}")
    out += ['', '== Agent calls by month (interactive)'] + [f'{ts}  {n}' for (kind, ts), n in sorted(s['agent_by_month'].items()) if kind == 'interactive']
    if projects:   # project directory names stay off the ledger: they name the user's repositories
        out += ['', '== Agent calls by project (interactive, top 12)'] + [f'{n:5d}  {p}' for (kind, p), n in s['agent_by_proj'].most_common(40) if kind == 'interactive']
    out += ['', '== Tokens and catalog cost by kind / file / month / model',
            f"{'kind':12} {'file':14} {'month':8} {'model':24} {'msgs':>7} {'in':>10} {'cache_w':>12} {'cache_r':>14} {'out':>10} {'cost$':>10}"]
    agg = collections.Counter()
    for key in sorted(s['tok']):
        t = s['tok'][key]
        out.append(f"{key[0]:12} {key[1]:14} {key[2]:8} {key[3]:24} {s['msgs'][key]:7d} {t['input_tokens']:10d} {t['cache_creation_input_tokens']:12d} "
                   f"{t['cache_read_input_tokens']:14d} {t['output_tokens']:10d} {s['cost'][key]:10.2f}")
        agg[(key[0], key[3])] += s['cost'][key]
    out += ['', '== Catalog cost by kind and model (all months)'] + [f'{c:10.2f}  {kind:12} {model}' for (kind, model), c in sorted(agg.items(), key=lambda x: -x[1])]
    return '\n'.join(out)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    print(report(scan(claude_home.projects_dir(), local.skip_projects()), projects='--projects' in argv))


if __name__ == '__main__':
    main()
