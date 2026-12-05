#!/usr/bin/env python3
"""Where the routing stands on this machine, in one screen or one JSON.

Reads routing.json, catalog/models.json, the ledger, the agent files in
~/.claude/agents, git, the Claude Code version,
and says what is worth doing: a regression check after a Claude Code update,
a price check, a pull, an apply. The mod in mod/ draws this; /router check
prints it. Thresholds are stated in ADVICE_* below, not hidden.

Usage: python3 tools/status.py [--json] [--fetch]
"""
import argparse
import collections
import math
import datetime
import json
import os
import platform
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'tools'))
sys.path.insert(0, str(HERE / 'bench/common'))
import decide  # noqa: E402
import fixed_text  # noqa: E402,F401  (what consumption counts in usage['fixed'])
import claude_home  # noqa: E402
sys.path.insert(0, str(HERE / 'catalog'))
import price  # noqa: E402
import agent_files  # noqa: E402
import agent_sources  # noqa: E402
import upgrade  # noqa: E402
import changes  # noqa: E402
import consumption  # noqa: E402
import overrides  # noqa: E402
import routed_log  # noqa: E402
import local  # noqa: E402
import savings  # noqa: E402

ADVICE_PRICE_DAYS = 30     # prices verified longer ago than this: check the sources
ADVICE_LEDGER_DAYS = 35    # no usage ledger for this long: write one
ADVICE_REGRESS_DAYS = 60   # no regression check for this long: run one
USAGE_DAYS = 30            # the consumption window the suggestions are computed on
# Cost of a task at this effort divided by its cost at low, measured on results/cell8 repo_fix
# (24 tasks, every effort solved every task): the only effort sweep with more than one tier.
# Keyed by tier: the ratios were measured on Opus 5.5 and Fable 5.1 and are applied to any version of the tier the transcripts
# run on (a 5.2 row dropped out of the suggestions when the key was the 5.1 id); the stale-model advice says when that is a guess.
EFFORT_RATIO = {'xhigh': {'opus': 1.30, 'fable': 1.52}, 'high': {'opus': 1.06, 'fable': 1.16}}
TIER_COMPARE_MSGS = 50        # messages on the other tier in the window before the pane compares your own Opus and Fable rows
PREFIX_TOKENS = 23000         # what every request carries on this machine after the pruning (results/prefix): the floor of a spawn's cost
PREFIX_SHARE_HOT = 0.6        # a call whose cost was mostly its prefix bought little work for its spawn
PREFIX_MIN_CALLS = 3          # such calls of one class before the line is worth drawing
RUNG_MARGIN = 0.02            # a rung's rate may sit this far under the default's (the decision margin)
RUNG_MIN_N = 20               # trials behind a rung before a struggling family is sent to it
UNMEASURED_MODEL_FLOOR = 1.0  # dollars in the window on a model no family has receipts for before the advice names it
# Opus 5.5 cost per success divided by Fable 5.1's on the families where both were run at the same effort:
# repo_fix 0.178/0.481 = 0.37, web_research 0.12/0.30 = 0.40 (results/cell8), same results on both.
OPUS_OVER_FABLE_TOKENS = (0.925, 1.0)   # results/cell8: Opus 5.5 cost 37-40% of Fable 5.1 on the same tasks, at a 0.40 list-price ratio (4 vs 10 in):
                                          # the tokens' own ratio, which prices against any Fable id (tier_saving)
OPUS_ID = 'claude-opus-5-5'              # the Opus the sweep measured
WEB_RESEARCHER_COST = 0.022   # Haiku low per fact lookup, 76/78 correct (results/cell8)
FIND_FEATURE_COST = 0.0046    # Haiku low per code search, 214/216 found (routing.json evidence)
BROWSER_FLOW_COST = 0.0367    # Haiku low per browser flow, 63/63 on the toy app (routing.json evidence)
SUGGESTION_FLOOR = 0.5        # a known saving below this many dollars per window is not worth a line
# Which measured family stands behind each class of Agent call the consumption scan sees.
CLASS_FAMILY = {'code-explore': 'find_feature', 'fact-lookup': 'web_research', 'browser-flow': 'browser_flow', 'code-change': 'repo_fix',
                'research-synthesis': 'research_synthesis'}
STRUGGLE_MIN_N = 8            # calls of one class in one project before its struggle rate means anything
CONTEXT_MSGS = 200            # main-session messages in a project before its context size means anything
CONTEXT_TOKENS = 150000       # mean tokens re-read per message above which a project gets the context suggestion
CONTEXT_TARGET = 100000       # what one task's session tends to need: the re-reading above it is what splitting could save
IDLE_COMPACT_TOKENS = 200000  # from here Claude Code (2.1.299+) compacts an idle session itself before the cache expires
SKILL_COMMAND_SHARE = 0.3    # a skill body with this share of shell in fenced blocks reads as a procedure a script could hold
NEXT_TIER = {'haiku': 'sonnet', 'sonnet': 'opus', 'opus': 'fable', 'fable': 'fable'}
CLASS_LABEL = {'code-explore': 'code searches', 'fact-lookup': 'fact lookups', 'browser-flow': 'browser flows',
               'research-synthesis': 'research notes', 'code-change': 'code changes', 'code-review': 'code reviews', 'other': 'other calls'}
AGENTS_DIR = claude_home.agents_dir()     # CLAUDE_CONFIG_DIR moves these (tools/claude_home.py)
UNUSED_DIR = claude_home.unused_dir()


sh = claude_home.sh


def claude_version():
    exe = shutil.which('claude')
    if not exe:
        return None
    _, out, err = sh([exe, '--version'])
    # The first version-shaped word: a tool manager (mise) may print its own notice first.
    m = re.search(r'\d+\.\d+\.\d+\S*', out) or re.search(r'\d+\.\d+\.\d+\S*', err)
    return m.group(0) if m else None


def git_state(fetch):
    git = shutil.which('git')
    if not git or not (HERE / '.git').exists():
        return {'path': str(HERE), 'is_repo': False}
    fetched = False
    if fetch:
        rc, _, _ = sh([git, 'fetch', '-q', '--prune'], cwd=HERE, timeout=90)   # --prune: a remote branch renamed away shows as [gone]
        fetched = rc == 0
    _, head, _ = sh([git, 'rev-parse', '--short', 'HEAD'], cwd=HERE)
    _, tag, _ = sh([git, 'tag', '--points-at', 'HEAD', '--list', 'v*'], cwd=HERE)
    _, branch, _ = sh([git, 'rev-parse', '--abbrev-ref', 'HEAD'], cwd=HERE)
    _, dirty, _ = sh([git, 'status', '--porcelain'], cwd=HERE)
    rc, lr, _ = sh([git, 'rev-list', '--left-right', '--count', 'HEAD...@{u}'], cwd=HERE)
    ahead = behind = None
    if rc == 0 and lr:
        ahead, behind = [int(x) for x in lr.split()]
    _, track, _ = sh([git, 'for-each-ref', '--format=%(upstream:short) %(upstream:track)', f'refs/heads/{branch}'], cwd=HERE)
    gone = track.split(' ', 1)[0] if track.endswith('[gone]') else None   # the upstream ref pruned away: the branch was renamed on the remote
    return {'path': str(HERE), 'is_repo': True, 'head': head, 'branch': branch, 'dirty': len(dirty.splitlines()),
            'ahead': ahead, 'behind': behind, 'fetched': fetched, 'tag': (tag.split() or [None])[0], 'upstream_gone': gone}


def widget_version():
    """The version in mod/.claude-plugin/plugin.json: what the directory publishes and the tag a release gets."""
    try:
        return json.loads((HERE / 'mod' / '.claude-plugin' / 'plugin.json').read_text(encoding='utf-8')).get('version')
    except (OSError, ValueError):
        return None


def version_tagged(version):
    """Whether tag v<version> exists in the checkout (a release is a tag; a version without one is not released yet)."""
    git = shutil.which('git')
    if not git or not version or not (HERE / '.git').exists():
        return None
    rc, out, _ = sh([git, 'tag', '--list', f'v{version}'], cwd=HERE)
    return bool(out.strip()) if rc == 0 else None


def install_state(version, git, agents, usage, wv, tagged, pins):
    """The installation, piece by piece: what the widget needs on this machine and whether it is there.
    Each item: name, ok (True / False / None when it cannot be known here), what, and the step when not ok."""
    items = []
    items.append({'name': 'Claude Code', 'ok': bool(version), 'what': version or 'claude CLI not on PATH', 'step': None if version else 'install Claude Code (claude.com/claude-code) or add claude to PATH'})
    items.append({'name': 'Python', 'ok': True, 'what': sys.version.split()[0], 'step': None})
    items.append({'name': 'git', 'ok': bool(shutil.which('git')), 'what': shutil.which('git') or 'not on PATH', 'step': None if shutil.which('git') else 'install git; the widget pulls and pins with it'})
    clone = bool(os.environ.get('MODEL_ROUTER_CLONE'))
    kind = "the install's clone" if clone else 'your checkout'   # outside the f-string: Python 3.10 refuses a backslash inside one
    where = f"{kind} at {git.get('path')}"
    items.append({'name': 'checkout', 'ok': git.get('is_repo', False), 'what': where + (f", {git['behind']} commit(s) behind origin" if git.get('behind') else ''),
                  'step': '/router pull' if git.get('behind') else (None if git.get('is_repo') else 'the folder is not a git checkout: reinstall the plugin or set the path in /config')})
    items.append({'name': 'widget version', 'ok': tagged is not False, 'what': f"{wv or '?'}" + (' (tagged)' if tagged else ' (no v-tag yet)' if tagged is False else ''),
                  'step': None if tagged is not False else 'python3 tools/release.py tags the version once committed'})
    items.append({'name': 'config dir', 'ok': True, 'what': str(claude_home.config_dir()) + (' (CLAUDE_CONFIG_DIR)' if os.environ.get('CLAUDE_CONFIG_DIR') else ''), 'step': None})
    routed = agents.get('routed') or []
    applied = [a for a in routed if a['state'] == 'applied']
    missing = [a['file'] for a in routed if a['state'] == 'missing']
    drifted = [a['file'] for a in routed if a['state'] == 'drifted']
    absent = [a['file'] for a in routed if a['state'] == 'absent']
    what = f"{len(applied)}/{len(routed)} routed agent files applied in {agents.get('dir')}"
    if missing:
        what += f"; not installed: {', '.join(missing)}"
    if drifted:
        what += f"; drifted: {', '.join(drifted)}"
    if absent:
        what += f"; not on this machine (not shipped here, nothing to install): {', '.join(absent)}"
    items.append({'name': 'routed agents', 'ok': not (missing or drifted), 'what': what, 'step': '/router setup (runs apply)' if (missing or drifted) else None})
    items.append({'name': 'agent files', 'ok': True, 'what': f"{agents.get('files', 0)} loaded, {agents.get('unused', 0)} parked in agents.unused", 'step': None if agents.get('files', 0) <= 20 or agents.get('unused') else '/router prune lists the ones nothing here has called'})
    outside = [p.name for p in agent_sources.outside_files(AGENTS_DIR)]
    unpinned = [f for f in outside if f not in pins]
    items.append({'name': 'agent sources', 'ok': not unpinned, 'what': f"{len(outside)} agent file(s) from outside this repository, {len(pins)} pinned" + (f"; unpinned: {', '.join(unpinned[:4])}" if unpinned else ''),
                  'step': f"/router agents pin {agent_sources.source_hint(AGENTS_DIR) or '<repository url>'}" if unpinned else None})
    sessions = (usage.get('fixed') or {}).get('sessions') or 0
    measured = bool(usage.get('fixed'))
    items.append({'name': 'transcripts', 'ok': usage['main']['total'] > 0, 'what': f"${usage['main']['total']:.2f} in {usage['days']} days" + (f", what every request carries measured over {sessions} session(s)" if measured else ', listing rows not found' if usage['main']['total'] > 0 else ' (none in the window yet)'),
                  'step': None if usage['main']['total'] > 0 else f"use Claude Code on this machine; the transcripts under {claude_home.projects_dir()} feed the pane"})
    return items


def variant_of(requires):
    s = ' '.join(requires or []).lower()   # routing.json writes "(KUnit)"; the evidence key is lower-case
    for v in ('kunit', 'vitest'):
        if v in s:
            return v
    return ''


def evidence_of(rf):
    """A family's variant ('kunit', 'vitest' or '') and the evidence cell of its default model, effort and variant in
    routing.json, {} when no cell has that key (the pane then shows no rate, not another cell's)."""
    d = rf.get('default') or {}
    model_id = decide.model_id(d.get('model'))
    variant = variant_of(rf.get('requires'))
    key = f"{model_id} {d.get('effort')}{'+' + variant if variant else ''}"
    return variant, ((rf.get('decided') or {}).get('evidence') or {}).get(key) or {}


def can_run(bench):
    """Whether this family's regression sample can run on this machine, and why not."""
    if bench == 'find_feature':
        spec = json.loads((HERE / 'bench/find_feature/tasks/lexical.json').read_text(encoding='utf-8'))
        tree = Path(local.resolve(spec['tree']))
        return (True, '') if tree.exists() else (False, f'needs the kernel tree {spec["tree"]} (local/config.json: kernel_tree)')
    if bench in ('fix_bug_hard', 'write_tests'):
        return False, 'needs a kernel worktree and KUnit build (regress.py --kernel-worktree): by hand'
    if bench == 'repo_fix':
        repos = sorted(p for p in (HERE / 'bench/repo_fix/repos').glob('*.json') if p.stem != 'example')
        if not repos or not (HERE / 'bench/repo_fix/tasks.json').exists():
            return False, 'needs a repository of your own: bench/repo_fix/repos/<name>.json and its tasks (local/README.md)'
        spec = json.loads(repos[0].read_text(encoding='utf-8'))
        clone, wts = Path(os.path.expanduser(spec['clone'])), Path(os.path.expanduser(spec['worktrees']))
        if not clone.exists() or not wts.exists():
            return False, f'needs the clone and worktrees under {spec["worktrees"]}'
        if not shutil.which('npx'):
            return False, 'needs node (npx) for vitest'
        return True, ''
    if bench in ('web_research', 'research_synthesis'):
        return (True, '') if shutil.which('claude') else (False, 'needs the claude CLI')
    if bench == 'browser_flow':
        return False, 'needs Chrome open (regress.py --browser): by hand'
    return False, 'no runner wired'


def regress_rows(path):
    """The per-family rows of a ledger/regress-*.md table."""
    rows = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.startswith('| ') or line.startswith('| Family') or line.startswith('|---'):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) >= 7:
            rows[cells[0]] = {'default': cells[1], 'sample': cells[2], 'successes': cells[3], 'verdict': cells[6]}
    return rows


REGRESS_NAME = re.compile(r'regress-(\d{4}-\d{2}-\d{2})-claude-(.+?)(?:-r(\d+))?\.md$')


def last_regress():
    """The newest ledger/regress-<date>-claude-<version>[-rN].md by date, then run number."""
    found = []
    for f in HERE.glob('ledger/regress-*.md'):
        m = REGRESS_NAME.match(f.name)
        if m:
            found.append(((m.group(1), int(m.group(3) or 1)), f, m))
    if not found:
        return None
    _, f, m = max(found, key=lambda x: x[0])
    return {'file': f.name, 'date': m.group(1), 'claude': m.group(2), 'run': int(m.group(3) or 1), 'rows': regress_rows(f)}


def ledger_dir():
    """Where tools/ledger.py writes this machine's entries: private state beside the change log, never the checkout (it is public)."""
    return claude_home.config_dir() / 'model-router' / 'ledger'


def last_usage():
    files = sorted(ledger_dir().glob('usage-*.md'))
    return files[-1].name[len('usage-'):-3] if files else None


def frontmatter(path):
    text = path.read_text(encoding='utf-8', errors='replace')
    if not text.startswith('---'):
        return {}
    parts = text.split('\n---', 2)
    out = {}
    for line in parts[0].splitlines()[1:]:
        if ':' in line:
            k, v = line.split(':', 1)
            out[k.strip()] = v.strip()
    return out


def agents_state(routing):
    routed = []
    for file, spec in (routing.get('agents') or {}).items():
        want = f"{spec['model']} {spec['effort']}"
        p = agent_files.locate(AGENTS_DIR, file)   # at the top of the folder, or in a folder under it
        if p is None:
            # missing: the repository ships it (agents/), apply installs it; absent: an agent file this machine does not have
            state = 'missing' if (HERE / 'agents' / file).exists() else 'absent'
            routed.append({'file': file, 'family': spec.get('family'), 'want': want, 'have': None, 'state': state})
            continue
        fm = frontmatter(p)
        have = f"{fm.get('model', '-')} {fm.get('effort', '-')}"
        routed.append({'file': file, 'name': fm.get('name') or p.stem, 'family': spec.get('family'), 'want': want, 'have': have,
                       'state': 'applied' if have == want else 'drifted'})
    files = agent_files.count(AGENTS_DIR)
    unused = len(list(UNUSED_DIR.rglob('*.md'))) if UNUSED_DIR.exists() else 0
    return {'dir': str(AGENTS_DIR), 'files': files, 'unused': unused, 'routed': routed}


OVERRIDING_ENV = (
    ('CLAUDE_CODE_SUBAGENT_MODEL_FORCE', 'Claude Code ignores every agent file\'s model while it is set: the agent-file routing is dead until it is unset'),
    ('CLAUDE_CODE_EFFORT_LEVEL', 'overrides the agent files\' effort and the effort the router sets on a call'),
    ('CLAUDE_CODE_SUBAGENT_EFFORT', 'an unmeasured subagent inherits it, not the session\'s effort: the as-asked estimate assumes the session\'s'),
)


def read_settings():
    """~/.claude/settings.json (CLAUDE_CONFIG_DIR moves it), {} when absent or unreadable."""
    try:
        return json.loads((claude_home.config_dir() / 'settings.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def env_advice(env, settings):
    """One line per setting that defeats the routing without a word from the widget (code.claude.com/docs/en/sub-agents,
    2026-11-26): the three environment variables above, a permission rule on Agent(model:...) that can deny a routed call, and
    another PreToolUse hook on the Agent call."""
    out = [f"{var} is set ({env[var]}): {what}" for var, what in OVERRIDING_ENV if env.get(var)]
    rules = [r for r in ((settings.get('permissions') or {}).get('deny') or []) if isinstance(r, str) and r.startswith('Agent(model:')]
    if rules:
        out.append(f"permission rule {', '.join(rules)} in settings.json can deny a routed Agent call (Claude Code 2.1.331 matches the subagent's model)")
    # Another hook on the Agent call (a second router, a gate that demands a model): both see the call, and which rewrite wins
    # is not documented. Only a matcher that names Agent or Task is counted; a catch-all logger is not.
    others = []
    for entry in (settings.get('hooks') or {}).get('PreToolUse') or []:
        matcher = entry.get('matcher') if isinstance(entry, dict) else None
        if isinstance(matcher, str) and re.search(r'\b(Agent|Task)\b', matcher):
            cmds = [h.get('command') or h.get('type') or '?' for h in entry.get('hooks') or [] if isinstance(h, dict)]
            others.append(f"{matcher}: {'; '.join(str(c)[:80] for c in cmds) or '?'}")
    if others:
        out.append(f"another PreToolUse hook in settings.json acts on Agent calls ({' | '.join(others)}): "
                   "it and the router both see each call and which one's model wins is not documented; keep one")
    return out


def catalog_prices(catalog):
    """The catalog's rates per Anthropic model id, $ per million tokens, for the widget: input, output, cache read (the
    published rule, in * 0.1, where the catalog has not verified it), cache write at the 5m and the 1h multiplier. The widget
    prices a session's tokens from this by exact id, so a new generation (opus-5, haiku-4-5) is never priced as its tier."""
    out = {}
    for mid, m in catalog['models'].items():
        if m.get('provider') != 'anthropic':
            continue
        r = price.rates(m)
        if r is None:
            continue
        out[mid] = {'in': round(r['in'] * 1e6, 4), 'out': round(r['out'] * 1e6, 4), 'read': round(r['cache_read'] * 1e6, 4),
                    'write_5m': round(r['write_5m'] * 1e6, 4), 'write_1h': round(r['write_1h'] * 1e6, 4)}
    return out


def tier_saving(fable_id, catalog=None):
    """What moving this Fable id's main-session spend to Opus 5.5 would save, as a (low, high) share: the measured tokens ratio
    times the two ids' list input prices. Fable 5.1 (10 in): 0.60-0.63; Fable 5.2 (8 in): 0.50-0.54. (None, None) when a price is missing."""
    cat = catalog or price.catalog()
    f, o = price.model_entry(fable_id, cat), price.model_entry(OPUS_ID, cat)
    if not f or not o or not f.get('input_per_mtok') or not o.get('input_per_mtok'):
        return None, None
    ratio = o['input_per_mtok'] / f['input_per_mtok']
    return 1 - OPUS_OVER_FABLE_TOKENS[1] * ratio, 1 - OPUS_OVER_FABLE_TOKENS[0] * ratio


def tier_label(model_id):
    """'Fable 5.2' for claude-fable-5-2, 'Opus 5.5' for claude-opus-5-5, the id itself when it does not read that way."""
    m = re.match(r'claude-(haiku|sonnet|opus|fable)-(\d+)(?:-(\d+))?', model_id or '')
    return f"{m.group(1).capitalize()} {m.group(2)}{'.' + m.group(3) if m.group(3) else ''}" if m else (model_id or '?')


def tier_of(model_id):
    """'haiku', 'sonnet', 'opus' or 'fable' from a model id of any version ('claude-fable-5-2'), '' for anything else."""
    m = (model_id or '').lower()
    return next((t for t in ('haiku', 'sonnet', 'opus', 'fable') if t in m), '')


def unmeasured_models(usage, routing):
    """The model ids of the window's rows (main sessions and subagent calls) that no family's evidence names: the routing has
    no receipts for them, so what the pane says about them is a ratio from another model. Most used first."""
    known = {key.split(' ')[0] for rf in routing['families'].values() for key in ((rf.get('decided') or {}).get('evidence') or {})}
    seen, spend = collections.Counter(), collections.Counter()
    for r in usage['main']['rows']:
        if r['model'].endswith('(no price)'):   # its own advice line names it
            continue
        mid = r['model'].split(' ')[0]
        seen[mid] += r['msgs']; spend[mid] += r['cost']
    for c in usage['subagents'].get('calls', []):
        if c.get('window') == 'cur' and c.get('model'):
            seen[c['model']] += 1; spend[c['model']] += c.get('cost') or 0
    return [{'model': m, 'msgs': n, 'cost': round(spend[m], 2)} for m, n in seen.most_common()
            if m not in known and m != '?' and not m.startswith('<') and not m.endswith('(no price)')]


def prefix_cost_share(call):
    """The share of a call's cost that was its fixed prefix: PREFIX_TOKENS re-read on each request from the cache the session
    already wrote (a spawn shares it: nothing is written again), at the model's cache-read rate, and never more than the call's
    own cache-read tokens; None when the call has no price or no requests. Cents on any model: a call whose whole cost is that
    bought nothing but its arrival."""
    msgs, cost, tok = call.get('msgs') or 0, call.get('cost'), call.get('tok') or {}
    entry = price.model_entry(call.get('model')) if call.get('model') else None
    r = price.rates(entry) if entry else None
    if not msgs or not cost or r is None:
        return None
    read = min(PREFIX_TOKENS * msgs, tok.get('cache_read_input_tokens', PREFIX_TOKENS * msgs) or 0)
    return min(1.0, read * r['cache_read'] / cost)


TIER_RANK = {'haiku': 0, 'sonnet': 1, 'opus': 2, 'fable': 3}   # the Claude tiers, cheapest first


def escalation_rung(rf):
    """Where a family's escalation goes before "as asked": routing.json's step_up when its evidence cell (same variant) has the
    twenty trials and the default's rate, else the cheapest stronger Claude model whose cell does: a different, bigger model is
    the point of a rung, not a higher rate. None when nothing clears the bar. `model` is the alias the widget spawns with,
    `model_id` the catalog id."""
    d = rf.get('default') or {}
    variant, dev = evidence_of(rf)
    dn = dev.get('n', 0) - dev.get('not_model', 0) if dev else 0
    if not d.get('model') or not dn:
        return None
    # The default's own rate, less the decision margin: a rung is for the task the default just failed, so a candidate at the same
    # measured rate on another model is what is wanted; the Wilson bar would refuse a 26/26 cell against a 76/78 one for its n alone.
    floor = dev.get('success', 0) / dn - RUNG_MARGIN
    cells = (rf.get('decided') or {}).get('evidence') or {}

    def clears(mid, eff):
        ev = cells.get(f"{mid} {eff}{'+' + variant if variant else ''}") or {}
        n = ev.get('n', 0) - ev.get('not_model', 0)
        return ev if n >= RUNG_MIN_N and ev.get('success', 0) / n >= floor else None

    def rung(mid, eff, ev, why):
        n = ev.get('n', 0) - ev.get('not_model', 0)
        return {'model': decide.ALIAS.get(mid, mid), 'model_id': mid, 'effort': eff, 'rate': f"{ev.get('success', 0)}/{n}", 'cost_per_success': ev.get('cost_per_success'), 'why': why}

    su = rf.get('step_up') or {}
    if su.get('model') and su.get('effort'):
        ev = clears(decide.model_id(su['model']), su['effort'])
        if ev:
            return rung(decide.model_id(su['model']), su['effort'], ev, 'step_up in routing.json')
    default_rank = TIER_RANK.get(tier_of(decide.model_id(d['model'])), -1)
    best = None
    for key, ev in cells.items():
        mid, _, rest = key.partition(' ')
        eff, _, var = rest.partition('+')
        if not mid.startswith('claude-') or var != variant or ev.get('cost_per_success') is None:
            continue
        if TIER_RANK.get(tier_of(mid), -1) <= default_rank or not clears(mid, eff):
            continue
        if best is None or ev['cost_per_success'] < best['cost_per_success']:
            best = rung(mid, eff, ev, f"the cheapest stronger model at the default's rate ({floor + RUNG_MARGIN:.3f}) or above, {RUNG_MIN_N}+ trials")
    return best


def binom_tail(n, s, p):
    """P(X <= s) for X ~ Binomial(n, p): the one-sided tail regress.py judges a sample by."""
    return sum(math.comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(0, s + 1))


def check_floor(n, p0, alpha=0.05):
    """The most successes out of n that regress.py still calls REGRESSED against a decided lower bound p0 (None when even
    0/n passes): the power of a small sample in one number, so 'ok 6/6' says what it could have caught."""
    if not n or p0 is None:
        return None
    fails = [s for s in range(0, n + 1) if binom_tail(n, s, p0) < alpha]
    return max(fails) if fails else None


def days_since(iso, today):
    try:
        return (today - datetime.date.fromisoformat(iso)).days
    except (TypeError, ValueError):
        return None


def suggest(usage, agents, routing=None):
    """Where the last USAGE_DAYS days could have consumed less for the same work, each with its evidence.

    kind: measured (a decided family covers it), extrapolated (measured on the benchmark's tasks,
    applied to sessions it did not measure) or unmeasured (the stake is known, no cheaper model is)."""
    out = []
    rows = usage['main']['rows']
    # 1. effort above low in main sessions
    hi = [r for r in rows if r['effort'] in EFFORT_RATIO]
    if hi:
        spend = sum(r['cost'] for r in hi)
        lo = hi_ = 0.0
        for r in hi:
            ratios = EFFORT_RATIO[r['effort']]
            rr = ratios.get(tier_of(r['model']))
            rs = [rr] if rr else list(ratios.values())
            lo += r['cost'] * (1 - 1 / max(rs)) if rr else r['cost'] * (1 - 1 / min(rs))
            hi_ += r['cost'] * (1 - 1 / min(rs)) if rr else r['cost'] * (1 - 1 / max(rs))
        lo, hi_ = min(lo, hi_), max(lo, hi_)
        out.append({'id': 'effort', 'kind': 'extrapolated', 'stake': round(spend, 2), 'saving': [round(lo, 2), round(hi_, 2)],
                    'title': f"main sessions at high/xhigh effort: ${spend:.0f} in {USAGE_DAYS} days",
                    'basis': 'results/cell8: xhigh cost 1.30x (Opus) to 1.52x (Fable) of low, high 1.06x to 1.16x, same 24/24 fixes at every effort; '
                             'your sessions were not measured, so this is the sweep\'s ratio applied to them',
                    'action': 'start routine sessions with `claude --effort low` (or set effortLevel in settings.json); the next ledger shows the change'})
    # 2. fact lookups that did not go through the routed Web Researcher
    bc = usage['subagents']['by_class']
    fl = bc.get('fact-lookup')
    if fl and any(t != 'Web Researcher' for t in fl['types']):
        others = {t: v for t, v in fl['types'].items() if t != 'Web Researcher'}
        n = sum(others.values())
        tc = fl.get('type_cost')
        cost = round(sum(tc.get(t, 0.0) for t in others), 2) if tc else fl['cost']   # the calls that would move, not the Web Researcher's own
        out.append({'id': 'lookups', 'kind': 'measured', 'stake': cost, 'saving': [round(max(0.0, cost - n * WEB_RESEARCHER_COST), 2)] * 2,
                    'title': f"{n} fact lookups ran on {', '.join(f'{t} x{v}' for t, v in sorted(others.items(), key=lambda kv: -kv[1]))} (${cost:.2f}, last {fl['last'][:10]})",
                    'basis': f'web_research family: Haiku low 76/78 correct with sources at ${WEB_RESEARCHER_COST} each (results/cell8)',
                    'action': 'ask for the Web Researcher agent for lookups (model haiku, effort low in ~/.claude/agents/web-researcher.md)'})
    # 3. code searches that ran above haiku: the find_feature family covers them, the widget routes them
    ce = bc.get('code-explore')
    dear = {m: v for m, v in (ce or {}).get('models', {}).items() if m != '?' and not m.startswith('claude-haiku')}
    if dear:
        n = sum(v['n'] for v in dear.values()); cost = round(sum(v['cost'] for v in dear.values()), 2)
        out.append({'id': 'explore', 'kind': 'measured', 'stake': cost, 'saving': [round(max(0.0, cost - n * FIND_FEATURE_COST), 2)] * 2,
                    'title': f"{n} code searches above haiku (${cost:.2f} on {', '.join(m.removeprefix('claude-') for m in sorted(dear))}, last {ce['last'][:10]})",
                    'basis': f'find_feature family: Haiku low found 214/216 at ${FIND_FEATURE_COST} per search; the widget routes Explore calls when routing is ask or auto',
                    'action': '/router routing auto, so these calls run on haiku low without asking (or pick the measured option when the router asks)'})
    # 3b. browser flows that ran above haiku: the browser_flow family covers them, the widget routes them
    bf = bc.get('browser-flow')
    dear = {m: v for m, v in (bf or {}).get('models', {}).items() if m != '?' and not m.startswith('claude-haiku')}
    if dear:
        n = sum(v['n'] for v in dear.values()); cost = round(sum(v['cost'] for v in dear.values()), 2)
        out.append({'id': 'browser', 'kind': 'measured', 'stake': cost, 'saving': [round(max(0.0, cost - n * BROWSER_FLOW_COST), 2)] * 2,
                    'title': f"{n} browser flows above haiku (${cost:.2f} on {', '.join(m.removeprefix('claude-') for m in sorted(dear))}, last {bf['last'][:10]})",
                    'basis': f'browser_flow family: Haiku low drove 63/63 checklist flows at ${BROWSER_FLOW_COST} each, and 28/30 on a real store; the widget routes browser flows when routing is ask or auto',
                    'action': '/router routing auto, so browser flows run on haiku low without asking; or set model haiku, effort low in the agent file that drives them'})
    # 4. research notes: measured once the research_synthesis family is decided (routing.json), unmeasured before
    rs = bc.get('research-synthesis')
    fam = ((routing or {}).get('families') or {}).get('research_synthesis') or {}
    d = fam.get('default') or {}
    ev = ((fam.get('decided') or {}).get('evidence') or {})
    model_id = next((mid for mid, alias in decide.ALIAS.items() if alias == d.get('model')), d.get('model'))
    per = (ev.get(f"{model_id} {d.get('effort')}") or {}).get('cost_per_success') if d.get('model') else None
    dear = {m: v for m, v in (rs or {}).get('models', {}).items() if m != '?' and not m.startswith(str(model_id))} if per is not None else {}
    if dear:
        n = sum(v['n'] for v in dear.values()); cost = round(sum(v['cost'] for v in dear.values()), 2)
        out.append({'id': 'synthesis', 'kind': 'measured', 'stake': cost, 'saving': [round(max(0.0, cost - n * per), 2)] * 2,
                    'title': f"{n} research notes above {d['model']} (${cost:.2f} on {', '.join(m.removeprefix('claude-') for m in sorted(dear))}, last {rs['last'][:10]})",
                    'basis': f"research_synthesis family: {d['model']} {d['effort']} {(fam.get('evidence') or {}).get(d['model'] + ' ' + d['effort'], '')} on fact-dense notes "
                             f"with sources at ${per} per note (results/cell9); the prose beyond the facts is not judged",
                    'action': '/router routing auto, so research notes run on the decided model; keep the session model where you see the difference'})
    elif rs and rs['n'] and per is None:
        out.append({'id': 'synthesis', 'kind': 'unmeasured', 'stake': rs['cost'], 'saving': None,
                    'title': f"{rs['n']} research reports on general-purpose agents at the session model (${rs['cost']:.2f})",
                    'basis': 'no family grades report writing yet; the fact-lookup result (Haiku 76/78) does not transfer to synthesis',
                    'action': f"worth measuring next: a synthesis rubric family (GAPS.md open item); until then no blind downgrade"})
    # 5. Fable in main sessions where the measured families saw Opus equal
    fable = [r for r in rows if tier_of(r['model']) == 'fable']
    if fable:
        spend = sum(r['cost'] for r in fable)
        opus = [r for r in rows if tier_of(r['model']) == 'opus']
        om, fm = sum(r['msgs'] for r in opus), sum(r['msgs'] for r in fable)
        local, here = '', None
        if om >= TIER_COMPARE_MSGS and fm:
            # The A/B that already ran on this machine: cost per message on each tier, output cost apart (the part the model's
            # verbosity sets). Not the same work on both, so a hint beside the benchmark's ratio, not a measurement.
            oc, fc = sum(r['cost'] for r in opus) / om, spend / fm
            oo, fo = sum(r.get('out_cost', 0) for r in opus) / om, sum(r.get('out_cost', 0) for r in fable) / fm
            here = {'opus': {'msgs': om, 'per_msg': round(oc, 4), 'out_per_msg': round(oo, 4)}, 'fable': {'msgs': fm, 'per_msg': round(fc, 4), 'out_per_msg': round(fo, 4)},
                    'ratio': round(oc / fc, 2) if fc else None}
            local = (f"; on this machine in the window: Opus ${oc:.3f} per message over {om} msgs (output ${oo:.3f}), Fable ${fc:.3f} over {fm} "
                     f"(output ${fo:.3f}){f', Opus at {oc / fc:.0%} of Fable per message' if fc else ''}; not the same work on both, so a hint, not a measurement")
        ids = sorted({r['model'].split(' ')[0] for r in fable})
        other = [m for m in ids if m not in decide.ALIAS]   # a Fable id no family has receipts for
        # The saving per id: the measured tokens ratio at each id's own list price (Fable 5.2 is cheaper than 5.1, so Opus saves less there)
        by_id = {m: (sum(r['cost'] for r in fable if r['model'].split(' ')[0] == m), tier_saving(m)) for m in ids}
        lo = sum(c * (s[0] if s[0] is not None else 0.6) for c, s in by_id.values())
        hi = sum(c * (s[1] if s[1] is not None else 0.63) for c, s in by_id.values())
        priced = '; '.join(f"on {tier_label(m)} that is {s[0]:.0%}-{s[1]:.0%}" for m, (c, s) in by_id.items() if s[0] is not None and m != 'claude-fable-5-1')
        out.append({'id': 'tier', 'kind': 'unmeasured', 'stake': round(spend, 2),
                    'saving': [round(lo, 2), round(hi, 2)],
                    'title': f"main sessions on Fable: ${spend:.0f} in {USAGE_DAYS} days",
                    'basis': 'on the measured families Opus 5.5 matched Fable 5.1 (24/24 and 26/26) at 37-40% of the cost (results/cell8); '
                             'main-session work is not measured, so the saving is what it would be if that held'
                             + (f"; {priced}" if priced else '')
                             + (f"; your rows run on {', '.join(other)}, which no family has receipts for" if other else '') + local,
                    'here': here,
                    'action': 'try `claude --model opus` for routine sessions, `/router mark model opus` to start the before/after count, and compare the next ledger; '
                              'keep Fable where you see the difference'})
    # 6. spawns that paid mostly for their prefix: the smallest asks are cheaper inline (the delegation break-even)
    byc = collections.defaultdict(list)
    for c in usage['subagents'].get('calls', []):
        if c.get('window') == 'cur':
            sh = prefix_cost_share(c)
            if sh is not None:
                byc[c.get('class') or 'other'].append((c, sh))
    for cls, items in sorted(byc.items(), key=lambda kv: -sum(c['cost'] for c, _ in kv[1])):
        hot = [(c, sh) for c, sh in items if sh >= PREFIX_SHARE_HOT]
        cost = sum(c['cost'] for c, _ in hot)
        if len(hot) < PREFIX_MIN_CALLS or cost < SUGGESTION_FLOOR:
            continue
        mean_sh = sum(sh for _, sh in hot) / len(hot)
        mean_msgs = sum(c.get('msgs') or 0 for c, _ in hot) / len(hot)
        out.append({'id': f'prefix:{cls}', 'kind': 'learned', 'stake': round(cost, 2), 'saving': [0.0, round(cost * mean_sh, 2)],
                    'title': f"{len(hot)} of {len(items)} {CLASS_LABEL.get(cls, cls)} paid {mean_sh:.0%} of their cost for the {PREFIX_TOKENS // 1000}k prefix (${cost:.2f})",
                    'basis': f"a spawn re-reads the prefix from the session's cache on each of its requests ({mean_msgs:.1f} here) before it does anything: cents, "
                             f"and a call whose whole cost is that did nothing but arrive. The prefix size is results/prefix; the shares are this machine's "
                             f"transcripts; the saving is the prefix part, an upper bound (inline, the main session re-reads its own context instead)",
                    'action': 'the smallest asks (one grep, one lookup, one file) are cheaper inline in the main session; keep the spawns for work that reads more than it carries, '
                              'and batch the small asks of one kind into one spawn'})
    # 7. the largest subagent bucket is work no family covers: the router says nothing about it, and it should at least be named
    oth = bc.get('other')
    if oth and oth['n'] and oth['cost'] >= SUGGESTION_FLOOR and oth['cost'] >= max((b['cost'] for k, b in bc.items() if k != 'other'), default=0.0):
        descs = collections.Counter(c['description'] for c in usage['subagents'].get('calls', [])
                                    if c.get('window') == 'cur' and c.get('class') == 'other' and c.get('description'))
        top = '; '.join(f'"{d}"' for d, _ in descs.most_common(3))
        types = ', '.join(f'{t} x{n}' for t, n in sorted(oth['types'].items(), key=lambda kv: -kv[1])[:3])
        out.append({'id': 'other', 'kind': 'unmeasured', 'stake': oth['cost'], 'saving': None,
                    'title': f"{oth['n']} Agent calls of no measured kind ({types}): ${oth['cost']:.2f}, the largest subagent bucket",
                    'basis': 'no family covers them, so they run as asked and the router says nothing' + (f"; what they were: {top}" if top else ''),
                    'action': 'the kind that recurs here is the family to measure next (a bench/<family> with a checker, then decide.py); until then no blind downgrade'})
    return [g for g in out if g['saving'] is None or g['saving'][1] >= SUGGESTION_FLOOR]


def transcript_notes(usage):
    """What the transcripts could not say. Claude Code writes the agent list, the skill list, the hook text and the MCP
    instructions as rows of their own (2.1.28x on); a version without them, or one that renamed them, leaves usage['fixed']
    empty while the main sessions cost money, and a zero there would read as cheap. One advice line says so instead."""
    if ((usage.get('main') or {}).get('total') or 0) > 0 and not usage.get('fixed'):
        return ['the transcripts carry no listing rows (agent_listing_delta, skill_listing...): this Claude Code version writes them differently, '
                'so what every request carries is not measured; report the version at github.com/irlm/model-router/issues']
    return []


def suggest_fixed(fx, days=USAGE_DAYS, parked=0):
    """What the text every request carries cost in the window (tools/fixed_text.py), where something can be done:
    the agent list and the skill list by the entries nothing here used, and each loaded skill by what re-reading
    its body cost. Kind 'learned': this machine's transcripts, never the benchmark. A skill's line carries the
    digest of its body, so a skill that changed is a new line, even after the old one was dismissed. `parked`
    is how many agent files prune_agents.py already moved out: the transcripts in the window still carry the old
    list, so the line says the move is done and that the next sessions show it, instead of asking for it again."""
    if not fx:
        return []
    out = []
    over = (f"over {fx['requests']} main-session requests in {fx['sessions']} session{'s' if fx['sessions'] != 1 else ''} (characters / 4, from this machine's "
            "transcripts; a floor: the side requests Claude Code makes are not in them)")
    how = 'written to the cache when a session starts and when it comes back after the cache expired, and re-read on every request'
    a = (fx.get('parts') or {}).get('agents')
    if a and a.get('unused_n') and a.get('tokens'):
        save = round(a['cost'] * a['unused_tokens'] / a['tokens'], 2)
        big = ', '.join(f"{x['name']} {x['tokens']}" for x in a['largest_unused'][:4])
        if parked:
            title = (f"agent list: {parked} file{'s' if parked != 1 else ''} parked in ~/.claude/agents.unused; the sessions in the window still carried "
                     f"{a['n']} agents, {a['unused_n']} never called, ${a['cost']:.2f}")
            action = ('done: the next sessions carry the shorter list and this line shrinks as they enter the window (the pane line "agents" shows the '
                      'parked count now). /router prune revert brings the files back; /router prune lists any new file nothing has called')
        else:
            title = f"agent list: {a['unused_n']} of {a['n']} never called, ${a['cost']:.2f} to carry (about {a['tokens'] // 1000}k tokens in every request)"
            action = ('/router prune lists them (python3 tools/prune_agents.py --dry-run); /router prune move moves the agent files no transcript ever called to '
                      '~/.claude/agents.unused, folders kept (/router prune revert brings them back). Claude Code documents no setting that takes an agent out of the list')
        out.append({'id': 'fixed:agents', 'kind': 'learned', 'stake': a['cost'], 'saving': [save, save], 'title': title,
                    'basis': f"the agent descriptions are {how}: ${a['cost']:.2f} {over}. No Agent call in the last {days} days named {a['unused_n']} of them "
                             f"(about {a['unused_tokens'] // 1000}k tokens; largest: {big})",
                    'action': action})
    k = (fx.get('parts') or {}).get('skills')
    if k and k.get('unused_n') and k.get('tokens'):
        save = round(k['cost'] * k['unused_tokens'] / k['tokens'], 2)
        src = ', '.join(f"{x['source'] or 'your own and the bundled ones'} {x['n']} (about {x['tokens']} tokens)" for x in (k.get('unused_by_source') or [])[:5])
        out.append({'id': 'fixed:skills', 'kind': 'learned', 'stake': k['cost'], 'saving': [0.0, save],
                    'title': f"skill list: {k['unused_n']} of {k['n']} never loaded, ${k['cost']:.2f} to carry (about {k['tokens'] // 1000}k tokens in every request)",
                    'basis': f"the skill names and descriptions are {how}: ${k['cost']:.2f} {over}. Not loaded in the last {days} days, by where they come from: {src}. "
                             "The saving is an upper bound: a plugin's skills leave the list only with the plugin",
                    'action': "/router prune skills lists them, /router prune skills move sets them name-only in settings.json (reversible; /router prune all does agents and skills in one); by hand: /skill-doctor (Claude Code 2.1.261+) lists the unused skills with what each costs; then /skills: Space takes a skill of your own to "
                              "name-only or off (saved as skillOverrides in .claude/settings.local.json); a plugin's skills go with the plugin: claude plugin disable "
                              '<plugin>@<marketplace> --scope project in the projects that do not use it; in a skill you wrote, disable-model-invocation: true keeps '
                              '/name and drops the description'})
    for b in fx.get('bodies') or []:
        if b['cost'] < SUGGESTION_FLOOR:
            continue
        procedure = b['commands'] >= SKILL_COMMAND_SHARE
        share = f"{b['commands']:.0%} of it is shell in fenced blocks"
        out.append({'id': f"skill:{b['skill']}:{b['digest']}", 'kind': 'learned', 'stake': b['cost'],
                    'saving': [0.0, round(b['cost'] * b['commands'], 2)] if procedure else None,
                    'title': f"skill {b['skill']}: {b['loads']} load{'s' if b['loads'] != 1 else ''}, re-read on {b['requests']} requests, ${b['cost']:.2f}",
                    'basis': f"its body (about {b['tokens']} tokens) stays in the session from the load to the next compaction: ${b['cost']:.2f} {over}; {share}"
                             + ('. The saving is that share of the cost, an upper bound; the turns a single command saves are not counted' if procedure else ''),
                    'action': (f"ask Claude to move the fixed command sequences of {b['skill']} into a script in the skill's folder and keep SKILL.md to when to use it and the one "
                               "command (a script is run, not read: only its output enters the session); try the skill on a task before trusting the number; a plugin's skill is "
                               'replaced by its next update, so do it in a copy under ~/.claude/skills. This line comes back by itself when the body changes') if procedure else
                              ('its body is guidance, not a procedure: nothing can be run in its place; shorten it if it is yours, or /compact after the task it '
                               'served; a script would not make it cheaper')})
    return [g for g in out if g['saving'] is None or g['saving'][1] >= SUGGESTION_FLOOR]


# Which part of a realized window answers each suggestion: a class of Agent call, or the main sessions.
AGENT_SIDE = ('lookups', 'explore', 'browser', 'synthesis')   # suggestions on the Agent calls: disjoint, so they add up


def open_saving(suggestions):
    """The upper bound of what the suggestions could save together: the Agent-call ones summed, plus the largest of the others
    (they price the same main-session messages, each its own way). The pane's "up to" figure; a dismissed one is not open."""
    live = [g for g in suggestions if g.get('saving') and not g.get('dismissed')]
    on_agents = lambda g: g['id'] in AGENT_SIDE or g['id'].startswith('learned:')
    return sum(g['saving'][1] for g in live if on_agents(g)) + max([g['saving'][1] for g in live if not on_agents(g)] or [0])


SUGG_SCOPE = {'explore': ('class', 'code-explore'), 'browser': ('class', 'browser-flow'), 'synthesis': ('class', 'research-synthesis'),
              'lookups': ('class', 'fact-lookup'), 'effort': ('main', 'effort'), 'tier': ('main', 'model')}


def span_days(a, b):
    start = datetime.datetime.strptime(a[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=datetime.timezone.utc)
    end = datetime.datetime.strptime(b[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=datetime.timezone.utc) if b else datetime.datetime.now(datetime.timezone.utc)
    return max(0.0, (end - start).total_seconds() / 86400)


def verdicts(suggestions, latest, days):
    """Estimate against real, per suggestion, from the latest realized window: what the suggestion's class (or the
    main sessions) saved since the change, scaled to the window's length. States: not applied (the after side
    still runs what the suggestion wants changed), no calls yet, too early (under a day or too few units),
    holding (real at or above half the estimate), below estimate, wrong so far (dearer). The person decides."""
    for g in suggestions:
        scope = SUGG_SCOPE.get(g['id'])
        if not scope or not latest:
            continue
        est = g['saving'][1] if g['saving'] else None
        sd = span_days(latest['since'], latest.get('until'))
        real = {'since': latest['since'], 'span': latest.get('span'), 'est': est, 'saved': None, 'per_window': None, 'state': ''}
        if scope[0] == 'class':
            c = next((c for c in latest['classes'] if c['class'] == scope[1]), None)
            if not c:
                real['state'] = 'no calls since the change'
            else:
                dear = [m for m in c['after']['models'] if m != '?' and not m.startswith('claude-haiku')]
                applied = scope[1] != 'research-synthesis' and not dear or scope[1] == 'research-synthesis' and not any(m.startswith('claude-fable') or m.startswith('claude-opus') for m in c['after']['models'])
                real['saved'] = c['saved']
                if not applied:
                    real['state'] = 'not applied: the calls after the change still ran above the decided model'
                elif c['after']['n'] < 5 or sd < 1:
                    real['state'] = f"too early: {c['after']['n']} calls in {latest.get('span')}"
                else:
                    real['per_window'] = round(c['saved'] / sd * days, 2) if c['saved'] is not None else None
        else:
            m = latest['main']
            rows = [r for r in m['rows'] if r['after']]
            top = max(rows, key=lambda r: r['after']['msgs'])['after'] if rows else None
            top_row = max(rows, key=lambda r: r['after']['msgs']) if rows else None
            applied = bool(top_row) and (top_row['effort'] == 'low' if scope[1] == 'effort' else top_row['model'].startswith('claude-opus'))
            real['saved'] = m['saved']
            if not top:
                real['state'] = 'no messages since the change'
            elif not applied:
                real['state'] = f"not applied: main sessions still on {top_row['model'].removeprefix('claude-')} {top_row['effort']}"
            elif m['after']['msgs'] < 50 or sd < 1:
                real['state'] = f"too early: {m['after']['msgs']} msgs in {latest.get('span')}"
            else:
                real['per_window'] = round(m['saved'] / sd * days, 2) if m['saved'] is not None else None
        if real['per_window'] is not None and not real['state']:
            pw = real['per_window']
            real['state'] = 'wrong so far' if pw <= 0 else 'holding' if est is None or pw >= 0.5 * est else 'below estimate'
        g['real'] = real
    return suggestions


def slots(usage, routed, days):
    """The window in weekly slots, oldest first: spend, Agent calls, struggled calls, routed calls."""
    # Seven local days each, the newest ending today, the oldest clipped to the window's start: every call of the window is
    # in one slot (the old slots began a day after the window and left its first day in the total but in no slot).
    today = datetime.date.today()
    try:
        since = datetime.date.fromisoformat(usage['since'])
    except (KeyError, TypeError, ValueError):
        since = today - datetime.timedelta(days=days)
    bounds, end = [], today + datetime.timedelta(days=1)
    while end > since:
        start = max(since, end - datetime.timedelta(days=7))
        bounds.append((start, end)); end = start
    out = []
    for start, end in reversed(bounds):
        a, b = start.isoformat(), end.isoformat()
        calls = [c for c in usage['subagents']['calls'] if a <= consumption.local_day(c['ts']) < b]
        out.append({'since': a, 'until': (end - datetime.timedelta(days=1)).isoformat(),
                    'spend': round(sum(d['cost'] for d in usage.get('daily', []) if a <= d['date'] < b), 2),
                    'calls': len(calls), 'struggled': sum(1 for c in calls if c.get('retry_of') or c.get('errors', 0) >= consumption.ERROR_HEAVY or c.get('failed')),
                    'routed': sum(1 for r in routed if a <= consumption.local_day(r['at']) < b)})
    return out


def project_short(key):
    """A transcript project key without this machine's home prefix: -home-me-Projects-x -> Projects-x."""
    home = re.sub(r'[^A-Za-z0-9]', '-', str(Path.home()))
    return key[len(home) + 1:] if key.startswith(home + '-') else key


def learned_from(struggle, routing, ovr, threshold):
    """What this machine's own transcripts say, per project and class of Agent call: how many calls struggled
    (re-issued in the session, 3+ tool errors inside, or failed) against the rest of this machine, and how
    often sessions hit the context boundary. A cell is hot with at least STRUGGLE_MIN_N calls and a rate at
    or above the threshold and twice the rest of the machine: the threshold is the person's, the baseline is
    theirs too, so a project that asks differently is judged against their own other work. Suggestions of
    kind 'learned' never cite the benchmark; they say to read what failed first."""
    cells = struggle.get('cells') or {}
    flat = [(p, c, x) for p, cs in cells.items() for c, x in cs.items()]
    tot_n = sum(x['n'] for _, _, x in flat)
    tot_s = sum(x['struggled'] for _, _, x in flat)
    out_cells, sugg = [], []
    for p, c, x in sorted(flat, key=lambda t: -t[2]['n']):
        on, os_ = tot_n - x['n'], tot_s - x['struggled']
        base = os_ / on if on else 0.0
        rate = x['struggled'] / x['n'] if x['n'] else 0.0
        hot = x['n'] >= STRUGGLE_MIN_N and rate >= max(threshold, 2 * base)
        ov = (ovr.get(p) or {}).get(c)
        out_cells.append({'project': project_short(p), 'project_key': p, 'class': c, 'hot': hot, 'rate': round(rate, 3), 'baseline': round(base, 3),
                          'override': ov, **{k: x[k] for k in ('n', 'retries', 'error_heavy', 'failed', 'struggled', 'cost', 'examples')}})
        if hot and not ov:
            fam = CLASS_FAMILY.get(c)
            d = (((routing or {}).get('families') or {}).get(fam) or {}).get('default') or {} if fam else {}
            step = NEXT_TIER.get(d.get('model'), 'the next tier')
            what = [s for s, k in ((f"{x['error_heavy']} hit {consumption.ERROR_HEAVY}+ tool errors", x['error_heavy']),
                                   (f"{x['retries']} were re-issued", x['retries']), (f"{x['failed']} failed", x['failed'])) if k]
            sugg.append({'id': f'learned:{p}:{c}', 'kind': 'learned', 'stake': x['cost'], 'saving': None,
                         'title': f"{project_short(p)}: {x['struggled']} of {x['n']} {CLASS_LABEL.get(c, c)} struggled ({rate:.0%}; the rest of this machine {base:.0%})",
                         'basis': f"{'; '.join(what)}. Learned from this machine's transcripts, not from the benchmark; hot at {threshold:.0%} or twice the rest",
                         'action': f"read what failed first (Details lists them); if it is the task and not the tools, step up in that project: /router prefer {c} {step} low; or give those calls more context in the prompt"})
    out_sess = []
    for p, s in (struggle.get('sessions') or {}).items():
        per = s['compactions'] / s['sessions'] if s['sessions'] else 0.0
        out_sess.append({'project': project_short(p), 'project_key': p, 'per_session': round(per, 1), **s})
        ctx = s.get('ctx_per_msg') or 0
        if s['msgs'] >= CONTEXT_MSGS and ctx >= CONTEXT_TOKENS and s.get('read_cost'):
            above = round(s['read_cost'] * max(0.0, (ctx - CONTEXT_TARGET) / ctx), 2)
            idle = f"; {s['idle_returns']} returns after an idle hour re-wrote the cache for ${s['idle_cost']:.0f}" if s.get('idle_returns') else ''
            sugg.append({'id': f'context:{p}', 'kind': 'learned', 'stake': s['read_cost'], 'saving': [0.0, above],
                         'title': f"{project_short(p)}: {ctx // 1000}k tokens re-read per message over {s['msgs']} msgs: ${s['read_cost']:.0f} of its cost is re-reading context",
                         'basis': f"every turn re-reads the whole session from the server cache (cheap per token, not free); a session that holds several unrelated tasks re-reads all of them each turn{idle}. Learned from this machine's transcripts; the saving is the re-reading above {CONTEXT_TARGET // 1000}k tokens per message, an upper bound",
                         'action': 'one session per task (another terminal, or claude --resume), /clear between unrelated tasks, and come back within the hour; the fixed prefix stays cached across your sessions either way'})
        if (s.get('idle_cost') or 0) >= SUGGESTION_FLOOR:
            big = ctx >= IDLE_COMPACT_TOKENS
            native = (f"Claude Code 2.1.299+ compacts a session of {IDLE_COMPACT_TOKENS // 1000}k+ tokens by itself after ~54 idle minutes, before the hour (idleCompaction in "
                      "settings.json; it needs the terminal open and the computer awake), so a return here should have been cheap: check that it is on and that the machine was awake"
                      if big else
                      f"Claude Code compacts idle sessions by itself only from {IDLE_COMPACT_TOKENS // 1000}k tokens (CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS lowers it to 100k); "
                      f"below 200k nothing native helps, this machine's sessions here average {ctx // 1000}k per message")
            sugg.append({'id': f'idle:{p}', 'kind': 'learned', 'stake': s['idle_cost'], 'saving': [0.0, round(s['idle_cost'], 2)],
                         'title': f"{project_short(p)}: {s['idle_returns']} return{'s' if s['idle_returns'] != 1 else ''} after an idle hour re-wrote the cache for ${s['idle_cost']:.0f}",
                         'basis': f"the server cache lives an hour on a subscription; a session resumed after that re-writes its whole context at the cache-write price. "
                                  f"{native}. Learned from this machine's transcripts; the saving is the whole re-write, an upper bound",
                         'action': 'before leaving a session for more than an hour: /compact (keeps the thread, re-writes a summary), or /clear and start fresh when '
                                   'the task is done; coming back within the hour costs nothing extra'})
        if s['compactions'] >= 3 and per >= 2:
            sugg.append({'id': f'boundary:{p}', 'kind': 'learned', 'stake': 0.0, 'saving': None,
                         'title': f"{project_short(p)}: sessions hit the context boundary {per:.0f} times each ({s['compactions']} in {s['sessions']} session{'s' if s['sessions'] != 1 else ''})",
                         'basis': "each boundary is a compaction: the model goes on from a summary and loses detail. Learned from this machine's transcripts",
                         'action': 'split the work into smaller sessions or hand the bulk to subagents; a model change does not move the boundary'})
    out_sess.sort(key=lambda s: -s['msgs'])
    return {'cells': out_cells, 'sessions': out_sess[:8], 'threshold': threshold}, sugg


TOKEN_KINDS = ('input_tokens', 'output_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens')


def tok_total(t):
    return sum((t or {}).get(k, 0) or 0 for k in TOKEN_KINDS)


def price_tokens(tok, model):
    """What these tokens cost at MODEL's catalog rates; None when the model has no price."""
    entry = price.model_entry(model) if model else None
    if not entry or not tok:
        return None
    r = price.rates(entry)
    w5, w1 = price.cache_write_split(tok)   # the writes at their lifetime, as the actual side was priced (the CLI's default is 1h)
    return (tok.get('input_tokens', 0) * r['in'] + tok.get('output_tokens', 0) * r['out']
            + tok.get('cache_read_input_tokens', 0) * r['cache_read'] + w5 * r['write_5m'] + w1 * r['write_1h'])


def dominant(models):
    """The model that did most of a side's calls (ties: the dearer), or None."""
    named = {m: n for m, n in (models or {}).items() if m and m != '?'}
    return max(named, key=lambda m: (named[m], m)) if named else None


def same_work(after_calls, ref_model):
    """The saving from the model change alone: the after side's own tokens priced at the reference model's rates,
    minus what they really cost. Task size cancels out; what a different model does with the same ask does not."""
    if not ref_model:
        return None
    cf = actual = 0.0
    n = 0
    for c in after_calls:
        p = price_tokens(c.get('tok'), ref_model)
        if p is None or c.get('cost') is None:
            continue
        cf += p; actual += c['cost']; n += 1
    return round(cf - actual, 2) if n else None


def realized_savings(usage, events, families):
    """What the transcripts show for each recorded change (tools/changes.py), in its own window: from the
    change to the next one (or now), against the stretch before it (back to the previous change, or the
    window's start). The cost per unit of the same work on each side, times the units after: one Agent
    call of a class, one main-session message. Positive is saved, negative is dearer. Beside each class,
    the family's last regression verdict: the check that the cheaper model still does the work here."""
    segs = usage.get('segments')
    if not events or not segs:
        return None
    checks = {f['name']: f.get('last_check') for f in families}
    calls = usage['subagents']['calls']
    now = datetime.datetime.now(datetime.timezone.utc)

    def side(cs):
        priced = [c for c in cs if c['cost'] is not None]
        toks = sum(tok_total(c.get('tok')) for c in cs)
        return {'n': len(cs), 'cost': round(sum(c['cost'] or 0 for c in cs), 2),
                'per_call': round(sum(c['cost'] for c in priced) / len(priced), 4) if priced else None,
                'tok_per_call': round(toks / len(cs)) if cs else None,
                'per_mtok': round(sum(c['cost'] for c in priced) / toks * 1e6, 3) if priced and toks else None,
                'models': dict(collections.Counter(c['model'] or '?' for c in cs))}

    def per_msg(p):
        return round(p['main_total'] / p['main_msgs'], 4) if p['main_msgs'] else None

    def main_tok(p):
        t = collections.Counter()
        for r in p['main_rows']:
            t.update(r.get('tok') or {})
        return dict(t)

    def main_same_work(after_seg, ref):
        """The after segment's main-session tokens priced at the reference (model, effort)'s model rates, minus actual. None when
        the reference model is the after side's own: the same tokens at the same rate are the actual cost, so the figure would be
        0 whatever the change did (an effort change works through the token count); the per-message delta measures that case."""
        if not ref or top_pair(after_seg) and top_pair(after_seg)[0] == ref[0]:
            return None
        cf = price_tokens(main_tok(after_seg), ref[0])
        return round(cf - after_seg['main_total'], 2) if cf is not None else None

    def top_pair(p):
        rows = p['main_rows']
        return (max(rows, key=lambda r: r['msgs'])['model'], max(rows, key=lambda r: r['msgs'])['effort']) if rows else None

    def span(a, b):
        start = datetime.datetime.strptime(a[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=datetime.timezone.utc)
        end = datetime.datetime.strptime(b[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=datetime.timezone.utc) if b else now
        m = max(0, int((end - start).total_seconds() // 60))
        return f'{m} min' if m < 120 else f'{m / 60:.1f} h' if m < 48 * 60 else f'{m / 1440:.1f} days'

    # The baseline: everything before the first change. Each window is also measured against it, so the latest
    # window's baseline figures are what all the changes did together, while 'before' is the stretch just before.
    key = consumption.ts_key
    first = key(events[0]['at'])
    base_calls = {cls: side([c for c in calls if c['class'] == cls and key(c['ts']) < first]) for cls in {c['class'] for c in calls}}
    base_main = per_msg(segs[0])
    base_top = top_pair(segs[0])
    windows = []
    for i, ev in enumerate(events):
        at, prev = key(ev['at']), key(events[i - 1]['at']) if i else ''
        nxt = events[i + 1]['at'] if i + 1 < len(events) else None
        classes = []
        for cls in sorted({c['class'] for c in calls}):
            before_calls = [c for c in calls if c['class'] == cls and prev <= key(c['ts']) < at]
            after_calls = [c for c in calls if c['class'] == cls and key(c['ts']) >= at and (nxt is None or key(c['ts']) < key(nxt))]
            before, after = side(before_calls), side(after_calls)
            if not after['n']:
                continue
            per_call_saved = round((before['per_call'] - after['per_call']) * after['n'], 2) if before['per_call'] is not None and after['per_call'] is not None else None
            # The same work: the after calls' own tokens at the before side's dominant model, minus what they cost.
            sw = same_work(after_calls, dominant(before['models']))
            saved = sw if sw is not None else per_call_saved
            bpc = base_calls.get(cls, {}).get('per_call')
            vs_base = same_work(after_calls, dominant(base_calls.get(cls, {}).get('models')))
            if vs_base is None:
                vs_base = round((bpc - after['per_call']) * after['n'], 2) if bpc is not None and after['per_call'] is not None else None
            fam = CLASS_FAMILY.get(cls)
            classes.append({'class': cls, 'family': fam, 'before': before, 'after': after, 'saved': saved, 'saved_per_call': per_call_saved,
                            'same_work': sw is not None, 'ref_model': dominant(before['models']), 'vs_baseline': vs_base,
                            'baseline_per_call': bpc, 'check': checks.get(fam) if fam else None})
        b, a = segs[i], segs[i + 1]
        pb, pa = per_msg(b), per_msg(a)
        rb = {(r['model'], r['effort']): r for r in b['main_rows']}
        ra = {(r['model'], r['effort']): r for r in a['main_rows']}
        rows = [{'model': k[0], 'effort': k[1],
                 'before': {'msgs': rb[k]['msgs'], 'per_msg': round(rb[k]['cost'] / rb[k]['msgs'], 4)} if k in rb else None,
                 'after': {'msgs': ra[k]['msgs'], 'per_msg': round(ra[k]['cost'] / ra[k]['msgs'], 4)} if k in ra else None}
                for k in sorted(set(rb) | set(ra), key=lambda k: -((ra.get(k) or rb.get(k))['cost']))]
        per_msg_saved = round((pb - pa) * a['main_msgs'], 2) if pb is not None and pa is not None else None
        sw_main = main_same_work(a, top_pair(b))
        vs_base_main = main_same_work(a, base_top)
        if vs_base_main is None:
            vs_base_main = round((base_main - pa) * a['main_msgs'], 2) if base_main is not None and pa is not None else None
        bt, atk = tok_total(main_tok(b)), tok_total(main_tok(a))
        main = {'before': {'msgs': b['main_msgs'], 'cost': b['main_total'], 'per_msg': pb, 'tok_per_msg': round(bt / b['main_msgs']) if b['main_msgs'] else None},
                'after': {'msgs': a['main_msgs'], 'cost': a['main_total'], 'per_msg': pa, 'tok_per_msg': round(atk / a['main_msgs']) if a['main_msgs'] else None},
                'saved': sw_main if sw_main is not None else per_msg_saved, 'saved_per_msg': per_msg_saved, 'same_work': sw_main is not None,
                'basis': 'same-work' if sw_main is not None else 'per-message',
                'ref': top_pair(b), 'rows': rows, 'baseline_per_msg': base_main, 'vs_baseline': vs_base_main}
        # A change to the Agent calls (routing, apply, revert) is scored on them alone: the main sessions' delta is shown
        # but not credited, or a quiet day in the main session reads as the routing's saving. A mark is a note on
        # anything (an effort, a model), so everything counts for it.
        scored = 'all' if ev['kind'] == 'mark' else 'agents'
        main['scored'] = scored == 'all'
        saved = round(sum(c['saved'] or 0 for c in classes) + ((main['saved'] or 0) if scored == 'all' else 0), 2)
        vs_baseline = round(sum(c['vs_baseline'] or 0 for c in classes) + ((main['vs_baseline'] or 0) if scored == 'all' else 0), 2)
        windows.append({'since': ev['at'], 'until': nxt, 'span': span(ev['at'], nxt), 'kind': ev['kind'], 'what': ev['detail'], 'scored': scored,
                        'projected': ev.get('projected'), 'days': days_since(ev['at'][:10], datetime.date.today()),
                        'classes': classes, 'main': main, 'saved': saved, 'vs_baseline': vs_baseline, 'baseline_since': usage.get('since')})
    windows.reverse()
    return {'latest': windows[0], 'history': windows}

def collect(fetch=False):
    today = datetime.date.today()
    routing = json.loads((HERE / 'routing.json').read_text(encoding='utf-8'))
    catalog = json.loads((HERE / 'catalog/models.json').read_text(encoding='utf-8'))
    version = claude_version()
    families = []
    for fam, rf in routing['families'].items():
        d = rf.get('default') or {}
        bench = (decide.FAMILIES.get(fam) or {}).get('benches', [fam])[0]
        ok, why = can_run(bench)
        variant, ev = evidence_of(rf)
        step_up = escalation_rung(rf)
        families.append({'name': fam, 'bench': bench, 'status': rf.get('status'), 'model': d.get('model'), 'effort': d.get('effort'), 'step_up': step_up,
                         'requires': rf.get('requires') or [], 'variant': variant, 'rate': f"{ev['success']}/{ev['n'] - ev.get('not_model', 0)}" if ev else None,
                         'ci': ev.get('ci'), 'cost_per_success': ev.get('cost_per_success'), 'can_run': ok, 'why': why})
    models = [{'id': mid, 'verified': m.get('verified_date'), 'input': m.get('input_per_mtok'), 'output': m.get('output_per_mtok')}
              for mid, m in catalog['models'].items()]
    oldest = min((m['verified'] for m in models if m['verified']), default=None)
    reg = last_regress()
    git = git_state(fetch)
    agents = agents_state(routing)
    for f in families:
        f['last_check'] = (reg or {}).get('rows', {}).get(f['name'])
        lc = f['last_check']
        if lc and str(lc.get('sample', '')).isdigit() and f.get('ci'):
            # what the sample could have caught: 'ok 6/6' with a floor of 4 means 4/6 would have failed and 5/6 passed
            lc['fails_at'] = check_floor(int(lc['sample']), f['ci'][0])
    cutoff = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=USAGE_DAYS)).strftime('%Y-%m-%dT%H:%M')
    events = [e for e in changes.read() if e.get('at', '') >= cutoff]   # a change older than the window has no before side here
    usage = consumption.collect(USAGE_DAYS, splits=[e['at'] for e in events] or None)
    suggestions = suggest(usage, agents, routing)
    ovr = overrides.read()
    try:
        threshold = max(0.05, min(0.95, float(os.environ.get('MODEL_ROUTER_STRUGGLE', '25')) / 100))
    except ValueError:
        threshold = 0.25
    learned, learned_sugg = learned_from(usage.get('struggle') or {}, routing, ovr, threshold)
    suggestions += learned_sugg
    suggestions += suggest_fixed(usage.get('fixed'), parked=agents['unused'])
    realized = realized_savings(usage, events, families)
    verdicts(suggestions, realized['latest'] if realized else None, USAGE_DAYS)
    gone = overrides.dismissed()
    for g in suggestions:
        g['dismissed'] = g['id'] in gone
    routed = routed_log.read(USAGE_DAYS)
    week_slots = slots(usage, routed, USAGE_DAYS)

    advice = env_advice(os.environ, read_settings())
    if version and reg and reg.get('claude') and reg['claude'] != version:
        advice.append(f"Claude Code is {version}; the last regression check ran on {reg['claude']}: /router recheck")
    if reg and days_since(reg.get('date'), today) is not None and days_since(reg['date'], today) > ADVICE_REGRESS_DAYS:
        advice.append(f"last regression check was {days_since(reg['date'], today)} days ago: /router recheck")
    if not reg:
        advice.append('no regression check yet: /router recheck')
    for f in families:
        lc = f.get('last_check')
        if lc and lc['verdict'] not in ('ok',) and not lc['verdict'].startswith('skipped'):
            advice.append(f"{f['name']}: last check said '{lc['verdict']}' ({lc['successes']}/{lc['sample']}): read ledger/{reg['file']}")
    if reg:
        unchecked = [f['name'] for f in families if f.get('status') == 'decided' and f['can_run'] and not f.get('last_check')]
        if unchecked:
            advice.append(f"{len(unchecked)} decided famil{'y' if len(unchecked) == 1 else 'ies'} can run here and {'has' if len(unchecked) == 1 else 'have'} no regression check "
                          f"on this Claude Code version ({', '.join(unchecked)}): /router recheck")
    stale = [m for m in unmeasured_models(usage, routing) if m['cost'] >= UNMEASURED_MODEL_FLOOR]
    if stale:
        plans = routing.get('plan_for_unmeasured_models') or []
        runs = []
        for m in stale:
            for p in plans:
                if m['model'] == p['model'] or m['model'].startswith(p['model'] + '-'):
                    runs += [f"{f['family']} on {m['model']} (~${f['expected_cost_usd']})" for f in p.get('families', []) if f.get('run')][:2]
        names = ', '.join(f"{m['model']} (${m['cost']:.0f}, {m['msgs']} msgs)" for m in stale[:3])
        advice.append(f"no family has receipts for {names}: what the pane says about them is a ratio from other models"
                      + (f"; routing.json plans {', '.join(runs[:4])}" if runs else '') + "; python3 decide.py --dry-run lists what to run")
    age = days_since(oldest, today) if oldest else None
    if age is not None and age > ADVICE_PRICE_DAYS:
        advice.append(f"prices verified {age} days ago ({oldest}): check the sources in catalog/models.json, then decide.py")
    if git.get('upstream_gone'):
        advice.append(f"the branch {git.get('branch')} tracks {git['upstream_gone']}, which is gone from the remote (the default branch was renamed): "
                      "/router upgrade renames the local branch to follow it")
    if git.get('behind'):
        advice.append(f"repo is {git['behind']} commit(s) behind origin: /router pull")
    if git.get('dirty') and not os.environ.get('MODEL_ROUTER_CLONE'):   # the install's clone keeps local results uncommitted on purpose
        advice.append(f"{git['dirty']} uncommitted change(s) in the repo")
    for a in agents['routed']:
        if a['state'] == 'missing':
            advice.append(f"agent {a['file']} not installed yet (the repository ships it): /router apply")
        elif a['state'] == 'drifted':
            advice.append(f"agent {a['file']} is drifted (want {a['want']}, have {a['have']}): /router apply")
    usage_last = last_usage()
    clone = bool(os.environ.get('MODEL_ROUTER_CLONE'))   # the install's clone: the ledger prints to the pane, nothing is committed
    if not clone and (usage_last is None or (days_since(usage_last, today) or 0) > ADVICE_LEDGER_DAYS):
        advice.append(f"no usage ledger since {usage_last}: /router ledger")
    if not version:
        advice.append('claude CLI not found on PATH: nothing can run here')
    advice += transcript_notes(usage)
    newer = upgrade.advice()   # a newer version published on GitHub (the check the widget runs once a session, kept a day)
    if newer:
        advice.append(newer)
    advice += agent_sources.notes(AGENTS_DIR)
    wv = widget_version()
    tagged = version_tagged(wv)
    if tagged is False and not os.environ.get('MODEL_ROUTER_CLONE'):
        advice.append(f"widget {wv} has no tag v{wv} yet: python3 tools/release.py tags the committed version")
    pins = agent_sources.pinned_files(agent_sources.read())
    install = install_state(version, git, agents, usage, wv, tagged, pins)
    unpriced = [r for r in usage['main']['rows'] if r['model'].endswith('(no price)')]
    if unpriced:
        advice.append(f"{sum(r['msgs'] for r in unpriced)} messages in {USAGE_DAYS} days on model ids without a catalog price "
                      f"({', '.join(sorted(set(r['model'].split(' ')[0] for r in unpriced)))}): totals understate; add them to catalog/models.json")

    # The record that outlives the window: the months against the first one, and today's open saving beside its peak.
    try:
        savings.refresh()
        saved = savings.summary(savings.record_open(open_saving(suggestions), usage['main']['total'] + usage['subagents']['total']))
    except Exception as e:   # the record is a convenience: a status without it is still a status
        saved = {'baseline': None, 'months': [], 'saved_total': 0, 'open': None, 'lines': [], 'error': str(e)}

    return {'at': datetime.datetime.now().isoformat(timespec='minutes'), 'platform': platform.system(), 'host': platform.node(),
            'python': sys.version.split()[0], 'claude': version, 'repo': git,
            'routing': {'version': routing.get('version'), 'decided': routing.get('decided')},
            'families': families, 'agents': agents, 'widget': {'version': wv, 'tagged': tagged}, 'install': install,
            'catalog': {'verified_oldest': oldest, 'age_days': age, 'models': models, 'prices': catalog_prices(catalog),
                        'fees_verified': (catalog.get('fees') or {}).get('verified')},
            'ledger': {'usage_last': last_usage(), 'regress_last': reg}, 'advice': advice,
            'usage': {'days': usage['days'], 'since': usage['since'], 'main_total': usage['main']['total'], 'main_out_cost': usage['main']['out_cost'],
                      'main_rows': [{k: r[k] for k in ('model', 'effort', 'msgs', 'cost', 'out_cost')} for r in usage['main']['rows'] if r['cost'] >= 0.5 or r['model'].endswith('(no price)')],
                      'subagents_total': usage['subagents']['total'], 'subagent_calls': len(usage['subagents']['calls']),
                      'by_class': {k: {'n': v['n'], 'cost': v['cost'], 'types': v['types'], 'models': v.get('models', {}), 'last': v.get('last', '')} for k, v in usage['subagents']['by_class'].items()},
                      'daily': usage.get('daily', []),
                      'previous': {'since': usage['previous']['since'], 'main_total': usage['previous']['main_total'], 'subagents_total': usage['previous']['subagents_total']}},
            'suggestions': suggestions, 'fixed': usage.get('fixed'), 'learned': learned, 'overrides': ovr, 'slots': week_slots,
            'routed_window': {'n': len(routed), 'kept': sum(1 for r in routed if r.get('decision') == 'kept')},
            'unmeasured_models': stale,
            'changes': {'events': events[-5:], 'realized': realized['latest'] if realized else None, 'history': realized['history'] if realized else []},
            'savings': saved,
            'thresholds': {'price_days': ADVICE_PRICE_DAYS, 'ledger_days': ADVICE_LEDGER_DAYS, 'regress_days': ADVICE_REGRESS_DAYS, 'prefix_tokens': PREFIX_TOKENS}}


def doctor_text(s):
    """The installation as a checklist: one line per piece, `ok` or `to do` with the step."""
    out = [f"model-router installation on {s['host']} ({s['platform']}), widget {(s.get('widget') or {}).get('version') or '?'}"]
    todo = 0
    for it in s.get('install') or []:
        mark = 'ok   ' if it['ok'] else 'to do' if it['ok'] is False else '?    '
        todo += it['ok'] is False
        out.append(f"  {mark} {it['name']:<15} {it['what']}" + (f"\n        -> {it['step']}" if it['step'] and not it['ok'] else ''))
    out.append(f"{todo} step(s) to take" if todo else 'nothing missing')
    return '\n'.join(out)

def text(s):
    g = s['repo']
    sync = ('not a git checkout' if not g.get('is_repo') else
            ', '.join(x for x in [f"{g['dirty']} dirty" if g.get('dirty') else 'clean',
                                  (f"{g['behind']} behind" if g.get('behind') else 'up to date' if g.get('behind') == 0 else 'origin unknown'),
                                  f"{g['ahead']} ahead" if g.get('ahead') else ''] if x))
    out = [f"model-router  {s['at']}  {s['platform']}  Claude Code {s['claude'] or 'not found'}  repo {g.get('head', '-')} ({sync})",
           f"routing v{s['routing']['version']} decided {s['routing']['decided']}", '',
           f"{'family':<14}{'default':<22}{'evidence':<10}{'$/success':<11}{'here':<6}last check"]
    for f in s['families']:
        d = (f"{f['model']} {f['effort']}" + (' +' + f['variant'] if f['variant'] else '')) if f['model'] else 'none'
        lc = f.get('last_check')
        last = f"{lc['verdict']} {lc['successes']}/{lc['sample']}" if lc and lc['sample'] else (lc['verdict'] if lc else '-')
        if lc and lc.get('fails_at') is not None:
            last += f" (fails at <={lc['fails_at']}/{lc['sample']})"
        cost = f"{f['cost_per_success']:.4f}" if f.get('cost_per_success') is not None else '-'
        out.append(f"{f['name']:<14}{d:<22}{f['rate'] or '-':<10}{cost:<11}{'yes' if f['can_run'] else 'no':<6}{last}")
    away = [f['name'] for f in s['families'] if f.get('model') and f['model'] != 'inherit' and not f['can_run']]
    if away:
        out.append(f"not checkable here: {', '.join(away)} (their last check, if any, ran on another machine)")
    a = s['agents']
    applied = sum(1 for r in a['routed'] if r['state'] == 'applied')
    out += ['', f"agents: {a['files']} files in {a['dir']}, {a['unused']} unused; routed {applied}/{len(a['routed'])} applied",
            f"prices: verified {s['catalog']['verified_oldest']} ({s['catalog']['age_days']} days)   "
            f"ledger: usage {s['ledger']['usage_last']}, regress {(s['ledger']['regress_last'] or {}).get('date')} "
            f"on {(s['ledger']['regress_last'] or {}).get('claude')}", '']
    out += ['advice: nothing to do'] if not s['advice'] else ['advice:'] + [f"  - {x}" for x in s['advice']]
    u = s['usage']
    out += ['', f"consumption, last {u['days']} days since {u['since']} (catalog $ = headroom on a subscription): "
                f"main ${u['main_total']:.0f} (output ${u['main_out_cost']:.0f}), subagents ${u['subagents_total']:.0f} in {u['subagent_calls']} calls; "
                f"previous {u['days']} days: main ${u['previous']['main_total']:.0f}, subagents ${u['previous']['subagents_total']:.0f}"]
    for r in u['main_rows'][:8]:
        out.append(f"  {r['model']:<32}{r['effort']:<8}{r['msgs']:>6} msgs  ${r['cost']:>7.2f}")
    for cls, b in sorted(u['by_class'].items(), key=lambda kv: -kv[1]['cost']):
        out.append(f"  subagents {cls:<22}{b['n']:>4} calls ${b['cost']:>7.2f}  " + ', '.join(f'{t} x{n}' for t, n in b['types'].items()))
    fx = s.get('fixed')
    if fx:
        out += ['', f"carried by every request, whatever the task ({fx['requests']} requests in {fx['sessions']} sessions; tokens are characters / 4):"]
        for part, label in (('agents', 'agent list'), ('skills', 'skill list'), ('hooks', 'hook text at session start'), ('mcp', 'MCP server instructions')):
            x = fx['parts'].get(part)
            if x and x['tokens']:
                out.append(f"  {label:<28}{x['tokens']:>7} tokens  ${x['cost']:>6.2f}" + (f"  {x['unused_n']} of {x['n']} not used in the window" if 'n' in x else ''))
        for b in fx['bodies'][:5]:
            out.append(f"  skill {b['skill'][:34]:<34} {b['tokens']:>6} tokens  ${b['cost']:>6.2f}  {b['loads']} loads, on {b['requests']} requests, {b['commands']:.0%} commands")
    out += [''] + ((s.get('savings') or {}).get('lines') or []) + ['']
    if not s['suggestions']:
        out.append('suggestions: none from the last window')
    r = (s.get('changes') or {}).get('realized')
    if r:
        out.append(f"since {r['since']} ({r['kind']}: {r['what']}), {r.get('span', '')}: {'saved' if r['saved'] >= 0 else 'cost up'} ${abs(r['saved']):.2f}"
                   + (f" (projected ${r['projected']})" if r.get('projected') is not None else ''))
        out.append('')
    for g in s['suggestions']:
        sv = (f"saves ${g['saving'][0]:.0f}-{g['saving'][1]:.0f}" if g['saving'] and g['saving'][0] != g['saving'][1]
              else f"saves ${g['saving'][0]:.0f}" if g['saving'] else 'saving unknown')
        out += [f"[{g['kind']}] {g['title']}: {sv} per {u['days']} days", f"    basis: {g['basis']}", f"    do: {g['action']}"]
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--fetch', action='store_true', help='git fetch first, so behind/ahead are current')
    ap.add_argument('--doctor', action='store_true', help='the installation, piece by piece: ok or the step to take')
    args = ap.parse_args()
    s = collect(fetch=args.fetch)
    print(json.dumps(s) if args.json else doctor_text(s) if args.doctor else text(s))


if __name__ == '__main__':
    main()
