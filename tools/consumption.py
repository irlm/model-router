#!/usr/bin/env python3
"""What the last N days of interactive Claude Code work consumed, and on what.

Reads the local transcripts (~/.claude/projects): main sessions by model and
effort (the effort of each request is in its api-request row), and every Agent
call with the subagent it started, its model and its catalog-priced cost. Each
call is classified by its prompt (fact-lookup, research-synthesis, code-change,
code-explore, other); the classes are a keyword heuristic, say so when quoting
them. Catalog prices are API-equivalent: on a subscription they measure
rate-limit headroom, not a bill. tools/status.py turns this into suggestions.

Usage: python3 tools/consumption.py [--days 30] [--json]
"""
import argparse
import collections
import datetime
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / 'catalog'))
sys.path.insert(0, str(HERE / 'bench/common'))
import price  # noqa: E402
import local  # noqa: E402
import fixed_text  # noqa: E402
import claude_home  # noqa: E402

CAT = price.catalog(HERE / 'catalog/models.json')
ROOT = claude_home.projects_dir()   # CLAUDE_CONFIG_DIR moves it
BENCH = local.skip_projects()   # benchmark sessions on this machine (local/config.json), not the user's own work
AGENT_IDS = (re.compile(r'agentId\\?":\\?"([0-9a-f]{12,24})'), re.compile(r'\b([0-9a-f]{15,24}) \(internal ID'))
TOKENS = ('input_tokens', 'output_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens')

LOOKUP = ('what is the', 'which version', 'latest version', 'look up', 'find out', 'check the docs', 'docs for', 'default value',
          'release date', 'which release', 'when was', 'released', 'is it supported', 'what does the doc', 'current version', 'find the url')
# 'a report', not 'report': "report the failures" is what every command-running prompt says.
SYNTHESIS = ('research', 'compare', 'comparison', 'a report', 'the report', 'report on', 'compile', 'deep dive', 'survey', 'landscape', 'fact-dense',
             'summarize the', 'write up', 'notes that let')
CODE = ('fix', 'implement', 'refactor', 'write tests', 'write a test', 'write a unit test', 'add a test', 'bug', 'add a', 'change the', 'migrate',
        'upgrade', 'failing test')
# A prompt that runs a test command is not a research note, whatever else it says (the widget's RUNNER list).
RUNNER = ('failing test', 'test command', 'run the tests', 'run the test', 'npm test', 'vitest', 'pytest', 'cargo test', 'go test',
          'make test', 'tests pass', 'test passes', 'the suite')
# A prompt that delegates (the Agent tool, subagents) is an orchestrator: never a measured family, as in the widget.
ORCHESTRATE = ('agent tool', 'subagent', 'sub-agent', 'launch, in parallel', 'spawn a')
# A short question about the code in front of the model (a crash, a trace, a file, the project itself) is not a fact lookup for the Web Researcher
CODEREF = ('crash', 'stack trace', 'traceback', 'this repo', 'the repo', 'this code', 'the codebase', 'in the code', 'this function', 'the function', 'this file',
           'we use', 'this project', 'this monorepo', 'our own', 'in apps/')
FILE_RE = re.compile(r'\b[\w-]+\.(?:c|h|cc|cpp|py|ts|tsx|js|jsx|go|rs|java|rb|json|ya?ml|toml|md|sh|txt|php)\b')
BROWSER = ('in the browser', 'chrome', 'web page', 'the page at', 'fill the form', 'fill in the form', 'click', 'sign in', 'log in',
           'navigate to', 'open http', 'checklist', 'pass/fail')   # the same list the widget's router uses
# The risk floor: a fix or a browser flow that names one of these runs as asked, whatever family it reads as (the widget's RISK list).
RISK = ('auth', 'authentication', 'authorization', 'oauth', 'password', 'secret', 'credential', 'payment', 'billing', 'invoice', 'migration',
        'drop table', 'rm -rf', 'force push', '--force', 'production', 'deploy', 'deployment', 'terraform', 'kubectl', 'wipe', 'delete all')
FLOORED = frozenset({'repo_fix', 'browser_flow'})


def _phrase_re(words):
    """One pattern for a phrase list: each phrase whole (not inside another word: 'fix' is not in 'prefix', 'log in' not in
    'changelog in', 'auth' not in 'author') but with its plain inflections ('payments', 'clicked', 'https'). Letters and digits
    bound a word; punctuation does not, so '--force' and 'rm -rf' match as written."""
    alt = '|'.join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(r'(?<![a-z0-9])(?:' + alt + r')(?:s|es|ed|d|ing)?(?![a-z0-9])')


_RES = {}


def _hits(words, p):
    """The phrases of WORDS that occur whole in the lower-cased prompt P, in list order."""
    key = id(words)
    if key not in _RES:
        _RES[key] = {w: _phrase_re((w,)) for w in words}
    return [w for w, rx in _RES[key].items() if rx.search(p)]


def classify(subagent_type, prompt):
    """The kind of work an Agent call is, by agent type first, then by its prompt. code-explore, fact-lookup
    and browser-flow are measured families (tools/status.py CLASS_FAMILY); the rest are not, and no suggestion
    downgrades them. A code word anywhere makes the call a code change before the lookup and browser rules look at it:
    a wrong fact-lookup or browser-flow goes to haiku, a wrong code-change goes nowhere."""
    p = (prompt or '').lower()
    t = (subagent_type or '').lower()
    if subagent_type == 'Web Researcher':
        return 'fact-lookup'
    if subagent_type in ('Explore', 'Codebase Onboarding Engineer'):   # the types the widget routes as find_feature; a Plan agent is not measured
        return 'code-explore'
    # The type first (a browser agent is one whatever it is told; a reviewer is never a lookup), then the orchestrator rule
    # (a prompt that spawns agents is never routed, whatever else it says), then the prompt. The widget's matchFamily
    # keeps this order, and the test in tools/test_status.py runs the same cases through both.
    if 'browser' in t or subagent_type == 'Evidence Collector':
        return 'browser-flow'
    if 'review' in t:
        return 'code-review'
    if _hits(ORCHESTRATE, p):
        return 'other'
    if _hits(CODE, p):
        return 'code-change'
    if len(_hits(BROWSER, p)) >= 2:
        return 'browser-flow'
    if len(p) < 900 and _hits(LOOKUP, p) and not _hits(CODEREF, p) and not FILE_RE.search(p):
        return 'fact-lookup'
    if _hits(SYNTHESIS, p) and not _hits(RUNNER, p):
        return 'research-synthesis'   # a test run is not a research note, as in the widget's matchFamily
    return 'other'


def floor_word(prompt, family):
    """The risk word that holds a call of a floored family (repo_fix, browser_flow) as asked, or None: the phrase from RISK as
    listed ('payment' for "payments"), so the log and the widget name the same word."""
    if family not in FLOORED:
        return None
    hits = _hits(RISK, (prompt or '').lower())
    return hits[0] if hits else None


WORD = re.compile(r'[a-z]{4,}')
ERROR_HEAVY = 3   # tool errors inside one subagent's transcript that count as a struggle


def mark_retries(calls):
    """A call re-issued in the same session: same class, within the five calls before it, sharing 60% of its
    words (at least eight). Sets retry_of on the later call."""
    by_session = collections.defaultdict(list)
    for cid, c in calls.items():
        c['retry_of'] = None
        by_session[c.get('session')].append((c['ts'], cid))
    words = {cid: set(WORD.findall((c.get('prompt_text') or c.get('description') or '').lower())) for cid, c in calls.items()}
    for items in by_session.values():
        items.sort()
        for i, (_, cid) in enumerate(items):
            c = calls[cid]
            for _, pid in reversed(items[max(0, i - 5):i]):
                p = calls[pid]
                if p['class'] != c['class']:
                    continue
                a, b = words[pid], words[cid]
                if a and b and len(a & b) >= 8 and len(a & b) / len(a | b) >= 0.6:
                    c['retry_of'] = pid
                    break


def struggle_of(calls, sessions):
    """Per project and class of call: how many struggled (re-issued, error-heavy or failed); per project: the
    sessions' context boundaries and tool errors. Current window only."""
    cells = collections.defaultdict(lambda: collections.defaultdict(lambda: {'n': 0, 'retries': 0, 'error_heavy': 0, 'failed': 0, 'cost': 0.0}))
    for c in calls.values():
        if c['window'] != 'cur':
            continue
        x = cells[c['project']][c['class']]
        x['n'] += 1; x['cost'] += c['cost'] or 0.0
        x['retries'] += bool(c.get('retry_of')); x['error_heavy'] += c.get('errors', 0) >= ERROR_HEAVY; x['failed'] += bool(c.get('failed'))
        if (c.get('retry_of') or c.get('errors', 0) >= ERROR_HEAVY or c.get('failed')) and len(x.setdefault('examples', [])) < 3:
            x['examples'].append(f"{c['ts'][:10]} {c['description'] or c['type']}: {c.get('errors', 0)} tool errors" + (', re-issued' if c.get('retry_of') else '') + (', failed' if c.get('failed') else ''))
    for proj in cells:
        for x in cells[proj].values():
            x['cost'] = round(x['cost'], 2)
            x['struggled'] = min(x['n'], x['retries'] + x['error_heavy'] + x['failed'])
            x.setdefault('examples', [])
    by_proj = collections.defaultdict(lambda: {'sessions': 0, 'msgs': 0, 'errors': 0, 'compactions': 0, 'ctx_tokens': 0, 'read_cost': 0.0, 'write_cost': 0.0, 'idle_returns': 0, 'idle_cost': 0.0})
    for s in sessions.values():
        if s['msgs'] == 0 and s['compactions'] == 0:
            continue
        p = by_proj[s['project']]
        for k in ('sessions',):
            p[k] += 1
        for k in ('msgs', 'errors', 'compactions', 'ctx_tokens', 'read_cost', 'write_cost', 'idle_returns', 'idle_cost'):
            p[k] += s[k]
    for p in by_proj.values():
        for k in ('read_cost', 'write_cost', 'idle_cost'):
            p[k] = round(p[k], 2)
        p['ctx_per_msg'] = round(p['ctx_tokens'] / p['msgs']) if p['msgs'] else 0
    return {'cells': {p: dict(v) for p, v in cells.items()}, 'sessions': dict(by_proj)}


def local_day(ts):
    """The local calendar day of a transcript or log timestamp (UTC): the day the person worked, as the pane's bars and
    its 'days ago' count it; the UTC day put evening work on the next bar west of Greenwich. A timestamp without a zone
    (the minute-trimmed form calls once carried) is UTC too, not local: read as local it moved evening calls a day."""
    try:
        d = datetime.datetime.fromisoformat(ts.replace('Z', '+00:00'))
        if d.tzinfo is None:
            d = d.replace(tzinfo=datetime.timezone.utc)
        return d.astimezone().date().isoformat()
    except (AttributeError, ValueError):
        return (ts or '')[:10]


def ts_key(ts):
    """A UTC timestamp as 'YYYY-MM-DDTHH:MM:SS', comparable as a string whatever form it came in: a transcript's
    '...T10:15:30.000Z', a change log's '...T10:15Z' (minutes, written before 0.33.0) or '...T10:15:00Z', a trimmed
    '...T10:15'. Compared raw, ':' sorts before 'Z', so a main row at 10:15:30 fell before a change made at 10:15."""
    s = (ts or '').rstrip('Z')[:19]
    return s + ':00' if len(s) == 16 else s


def usage_delta(u, prev):
    """What a later row of the same message adds over the usage counted before it: the token kinds, the cache-write split
    (cache_creation.ephemeral_*) included, each floored at zero. Cost is linear in tokens, so pricing the delta prices the message once."""
    out = {k: max(0, (u.get(k) or 0) - (prev.get(k) or 0)) for k in TOKENS}
    cc, pc = u.get('cache_creation') or {}, prev.get('cache_creation') or {}
    if cc or pc:
        out['cache_creation'] = {k: max(0, (cc.get(k) or 0) - (pc.get(k) or 0)) for k in ('ephemeral_5m_input_tokens', 'ephemeral_1h_input_tokens')}
    return out


def by_class_of(calls):
    """The window's Agent calls summed per class: n and cost of the priced calls (a call whose subagent transcript was not matched
    has no cost: it is counted in 'unpriced', apart, and nowhere else, so a saving is never computed on a zero), the types and the
    cost per type (the lookup suggestion prices the calls it would move, not the Web Researcher's own), the models, the last call."""
    by_class = collections.defaultdict(lambda: {'n': 0, 'cost': 0.0, 'types': collections.Counter(), 'type_cost': collections.Counter(), 'unpriced': 0,
                                                'last': '', 'models': collections.defaultdict(lambda: {'n': 0, 'cost': 0.0})})
    for c in calls.values():
        if c['window'] != 'cur':
            continue
        b = by_class[c['class']]
        b['last'] = max(b['last'], c['ts'])
        if c['cost'] is None:
            b['unpriced'] += 1
            continue
        b['n'] += 1; b['types'][c['type']] += 1; b['type_cost'][c['type']] += c['cost']; b['cost'] += c['cost']
        bm = b['models'][c['model'] or '?']; bm['n'] += 1; bm['cost'] += c['cost']
    for b in by_class.values():
        b['cost'] = round(b['cost'], 2); b['types'] = dict(b['types']); b['type_cost'] = {k: round(v, 4) for k, v in b['type_cost'].items()}
        b['models'] = {m: {'n': v['n'], 'cost': round(v['cost'], 4)} for m, v in b['models'].items()}
    return by_class


def collect(days=30, now=None, splits=None):
    """The window's consumption; with `splits` (sorted ISO UTC times, the recorded changes), the current
    window is also cut into segments between them, so each change can be measured in its own window
    (tools/status.py realized_savings): segment i is the stretch before change i, segment i+1 the one after."""
    split_keys = [ts_key(sp) for sp in (splits or [])]   # the change log's minutes, comparable with a transcript's seconds
    now = now or datetime.datetime.now(datetime.timezone.utc)
    since_cur = (now - datetime.timedelta(days=days)).isoformat()
    since_prev = (now - datetime.timedelta(days=2 * days)).isoformat()
    tok = collections.defaultdict(collections.Counter)      # (window, where, model, effort) -> token counts
    cost = collections.Counter(); out_cost = collections.Counter(); msgs = collections.Counter()
    calls = {}                                               # tool_use_id -> Agent call
    agent_of = {}                                            # tool_use_id -> agentId
    agent_cost = collections.Counter(); agent_model = {}
    agent_msgs = collections.Counter()                       # agentId -> its requests: each one re-reads the prefix
    agent_errors = collections.Counter()                     # agentId -> tool errors inside its transcript
    agent_tok = collections.defaultdict(collections.Counter)  # agentId -> tokens by kind: the size of its work
    ptok = collections.defaultdict(collections.Counter)       # (segment, where, model, effort) -> tokens by kind
    sessions = collections.defaultdict(lambda: {'project': '', 'msgs': 0, 'errors': 0, 'compactions': 0, 'ctx_tokens': 0, 'read_cost': 0.0,
                                                'write_cost': 0.0, 'idle_returns': 0, 'idle_cost': 0.0, 'prev_ts': None})   # main transcript -> counts (current window)
    daily = collections.Counter()                            # day -> catalog $ (main and subagents)
    pmsgs = collections.Counter(); pcost = collections.Counter()   # (segment, where, model, effort) when splits are set
    seen = {}                                                # message id -> the usage counted for it so far
    fixed = collections.defaultdict(fixed_text.Session)       # main transcript -> the lists and skill bodies it carries
    files = 0
    # A transcript last written before the earlier window began holds nothing inside it (its lines are no newer
    # than the file): skipped unread, which keeps a years-old ~/.claude/projects from being parsed on every refresh.
    too_old = (now - datetime.timedelta(days=2 * days + 1)).timestamp()
    for f in ROOT.glob('**/*.jsonl'):
        proj = f.relative_to(ROOT).parts[0]
        if any(b in proj for b in BENCH):
            continue
        try:
            if f.stat().st_mtime < too_old:
                continue
        except OSError:
            continue
        files += 1
        is_sub = 'subagents' in f.parts
        effort = None
        with f.open(encoding='utf-8', errors='replace') as fh:
            for line in fh:
                if not ('"api-request"' in line or '"assistant"' in line or 'agentId' in line or '"tool_use"' in line
                        or '"compact_boundary"' in line or '"is_error":true' in line or '"attachment"' in line or fixed_text.BODY_START in line):
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                t = r.get('type')
                if t == 'api-request':
                    effort = ((r.get('params') or {}).get('output_config') or {}).get('effort') or effort
                    continue
                ts = r.get('timestamp') or ''
                window = 'cur' if ts >= since_cur else 'prev' if ts >= since_prev else None
                m = r.get('message') or {}
                if not is_sub:
                    # What the session carries whatever the task (tools/fixed_text.py): read in order, from its first row
                    if t == 'attachment':
                        fixed[str(f)].attachment(r.get('attachment') or {})
                        continue
                    if t == 'system' and r.get('subtype') == 'compact_boundary':
                        fixed[str(f)].compact()
                    elif t == 'user' and fixed_text.BODY_START in line:
                        c = m.get('content')
                        body = c if isinstance(c, str) else ''.join(it.get('text', '') for it in c or [] if isinstance(it, dict) and it.get('type') == 'text')
                        if body.startswith(fixed_text.BODY_START):
                            fixed[str(f)].body(body, r.get('sourceToolUseID'), window == 'cur')
                if is_sub and r.get('agentId') and '"is_error":true' in line:
                    agent_errors[r['agentId']] += sum(1 for it in (m.get('content') or []) if isinstance(it, dict) and it.get('is_error'))
                if not is_sub and window == 'cur':
                    s = sessions[str(f)]; s['project'] = proj
                    if t == 'system' and r.get('subtype') == 'compact_boundary':
                        s['compactions'] += 1
                    elif t == 'user' and '"is_error":true' in line:
                        for it in (m.get('content') or []):
                            if isinstance(it, dict) and it.get('type') == 'tool_result' and it.get('is_error'):
                                s['errors'] += 1
                                if it.get('tool_use_id') in calls:
                                    calls[it['tool_use_id']]['failed'] = True
                if t == 'assistant' and isinstance(m.get('content'), list):
                    u, model, mid = m.get('usage') or {}, m.get('model') or '?', m.get('id')
                    prev = seen.get(mid) if mid else None
                    # One message is several rows (a block each) with the same id. Their usage is the same, so the first counts and
                    # the rest are skipped; a streamed message whose later rows carry rising counts adds only what the last one added.
                    if u and model != '<synthetic>' and (prev is None or (u.get('output_tokens') or 0) > (prev.get('output_tokens') or 0)):
                        first = prev is None
                        if mid:
                            seen[mid] = u
                        if not first:
                            u = usage_delta(u, prev)
                        entry = price.model_entry(model, CAT)
                        if not entry:
                            model = model + ' (no price)'
                        c = (price.price_usage(u, entry) or 0) if entry else 0
                        w5, w1 = price.cache_write_split(u)   # the writes by lifetime, kept with the tokens so a counterfactual prices them as the actual was
                        oc = u.get('output_tokens', 0) * price.rates(entry)['out'] if entry else 0
                        if not is_sub and first:
                            fixed[str(f)].request(u, price.rates(entry) if entry else None, ts, window == 'cur')
                        if window == 'cur' and not is_sub:
                            s = sessions[str(f)]
                            s['msgs'] += first
                            # The cache: what this turn re-read, what it wrote, and whether it came back after an idle hour
                            rt = price.rates(entry) if entry else None
                            rd, wr = u.get('cache_read_input_tokens', 0) or 0, u.get('cache_creation_input_tokens', 0) or 0
                            s['ctx_tokens'] += (u.get('input_tokens', 0) or 0) + rd + wr
                            if rt:
                                s['read_cost'] += rd * rt['cache_read']; s['write_cost'] += w5 * rt['write_5m'] + w1 * rt['write_1h']
                            gap = (datetime.datetime.fromisoformat(ts.replace('Z', '+00:00')) - s['prev_ts']).total_seconds() / 60 if s['prev_ts'] and ts else None
                            if gap is not None and gap > 60 and wr > 50000:
                                s['idle_returns'] += 1; s['idle_cost'] += (w5 * rt['write_5m'] + w1 * rt['write_1h']) if rt else 0.0
                            if ts:
                                s['prev_ts'] = datetime.datetime.fromisoformat(ts.replace('Z', '+00:00'))
                        if window:
                            key = (window, 'sub' if is_sub else 'main', model, effort or '?')
                            for k in TOKENS:
                                tok[key][k] += u.get(k, 0) or 0
                            msgs[key] += first; cost[key] += c; out_cost[key] += oc
                            if window == 'cur':
                                daily[local_day(ts)] += c
                                if splits:
                                    pk = (sum(1 for sp in split_keys if ts_key(ts) >= sp), 'sub' if is_sub else 'main', model, effort or '?')
                                    pmsgs[pk] += first; pcost[pk] += c
                                    for k in TOKENS:
                                        ptok[pk][k] += u.get(k, 0) or 0
                                    ptok[pk]['cache_write_5m'] += w5; ptok[pk]['cache_write_1h'] += w1
                        if is_sub and r.get('agentId'):
                            agent_cost[r['agentId']] += c; agent_model[r['agentId']] = model; agent_msgs[r['agentId']] += first
                            for k in TOKENS:
                                agent_tok[r['agentId']][k] += u.get(k, 0) or 0
                            agent_tok[r['agentId']]['cache_write_5m'] += w5; agent_tok[r['agentId']]['cache_write_1h'] += w1
                    for it in m['content']:
                        if not is_sub and isinstance(it, dict) and it.get('type') == 'tool_use' and it.get('name') == 'Skill':
                            fixed[str(f)].skill_call(it.get('id'), (it.get('input') or {}).get('skill'))
                        if isinstance(it, dict) and it.get('type') == 'tool_use' and it.get('name') in ('Agent', 'Task') and window:
                            inp = it.get('input') or {}
                            st = inp.get('subagent_type') or 'general-purpose'
                            calls[it.get('id')] = {'ts': ts, 'session': str(f), 'window': window, 'project': proj, 'type': st, 'model_asked': inp.get('model'),
                                                   'description': (inp.get('description') or '')[:60], 'prompt_chars': len(inp.get('prompt') or ''),
                                                   'prompt_text': (inp.get('prompt') or '')[:2000],
                                                   'class': classify(st, inp.get('prompt'))}
                elif t == 'user' and 'agentId' in line and isinstance(m.get('content'), list):
                    # one user row can hold several tool_results (parallel Agent calls): match each by its own text
                    results = [it for it in m['content'] if isinstance(it, dict) and it.get('type') == 'tool_result']
                    tur = r.get('toolUseResult') if isinstance(r.get('toolUseResult'), dict) else {}
                    for it in results:
                        text = json.dumps(it.get('content'))
                        found = next((mm.group(1) for rx in AGENT_IDS for mm in [rx.search(text)] if mm), None)
                        if not found and len(results) == 1 and tur.get('agentId'):
                            found = tur['agentId']
                        if found:
                            agent_of[it.get('tool_use_id')] = found
    for cid, c in calls.items():
        aid = agent_of.get(cid)
        c['agent'] = aid; c['cost'] = round(agent_cost.get(aid, 0.0), 4) if aid else None; c['model'] = agent_model.get(aid)
        c['errors'] = agent_errors.get(aid, 0) if aid else 0
        c['tok'] = dict(agent_tok[aid]) if aid else None
        c['msgs'] = agent_msgs.get(aid, 0) if aid else 0
        c.setdefault('failed', False)
    mark_retries(calls)
    struggle = struggle_of(calls, sessions)

    def rows(window):
        out = []
        for (w, where, model, eff), n in sorted(msgs.items(), key=lambda kv: -cost[kv[0]]):
            if w == window and where == 'main':
                out.append({'model': model, 'effort': eff, 'msgs': n, **{k: tok[(w, where, model, eff)][k] for k in TOKENS},
                            'cost': round(cost[(w, where, model, eff)], 2), 'out_cost': round(out_cost[(w, where, model, eff)], 2)})
        return out
    by_class = by_class_of(calls)
    today = datetime.datetime.now().date() if now is None or now.tzinfo is None else now.astimezone().date()
    day_list = [(today - datetime.timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]
    def segment(i):
        prow = [{'model': m, 'effort': e, 'msgs': n, 'cost': round(pcost[(p, w, m, e)], 2), 'tok': dict(ptok[(p, w, m, e)])}
                for (p, w, m, e), n in sorted(pmsgs.items(), key=lambda kv: -pcost[kv[0]]) if p == i and w == 'main']
        return {'main_rows': prow, 'main_total': round(sum(v for k, v in pcost.items() if k[0] == i and k[1] == 'main'), 2),
                'main_msgs': sum(v for k, v in pmsgs.items() if k[0] == i and k[1] == 'main')}
    sub_total = {w: round(sum(v for k, v in cost.items() if k[0] == w and k[1] == 'sub'), 2) for w in ('cur', 'prev')}
    main_total = {w: round(sum(v for k, v in cost.items() if k[0] == w and k[1] == 'main'), 2) for w in ('cur', 'prev')}
    return {'days': days, 'since': since_cur[:10], 'files': files, 'daily': [{'date': d, 'cost': round(daily[d], 2)} for d in day_list], 'struggle': struggle,
            'splits': splits, 'segments': [segment(i) for i in range(len(splits) + 1)] if splits else None,
            'main': {'rows': rows('cur'), 'total': main_total['cur'], 'out_cost': round(sum(v for k, v in out_cost.items() if k[0] == 'cur' and k[1] == 'main'), 2)},
            'subagents': {'calls': sorted((c for c in calls.values() if c['window'] == 'cur'), key=lambda c: c['ts']),
                          'by_class': dict(by_class), 'total': sub_total['cur']},
            'fixed': fixed_text.summary(fixed.values(), {c['type'] for c in calls.values() if c['window'] == 'cur'}),
            'previous': {'since': since_prev[:10], 'main_total': main_total['prev'], 'main_rows': rows('prev'), 'subagents_total': sub_total['prev']}}


def text(s):
    out = [f"consumption, last {s['days']} days (since {s['since']}), catalog-equivalent $ (headroom on a subscription)",
           f"{'main sessions':<34}{'msgs':>6}{'in':>9}{'out':>9}{'cache_r':>12}{'cache_w':>10}{'$':>8}{'out $':>8}"]
    for r in s['main']['rows']:
        out.append(f"  {r['model']:<20}{r['effort']:<12}{r['msgs']:>6}{r['input_tokens']:>9}{r['output_tokens']:>9}{r['cache_read_input_tokens']:>12}"
                   f"{r['cache_creation_input_tokens']:>10}{r['cost']:>8.2f}{r['out_cost']:>8.2f}")
    out.append(f"  {'total':<32}{'':>6}{'':>9}{'':>9}{'':>12}{'':>10}{s['main']['total']:>8.2f}{s['main']['out_cost']:>8.2f}")
    sub = s['subagents']
    out.append(f"subagent calls: {len(sub['calls'])} (${sub['total']:.2f}); classes are a keyword heuristic")
    for cls, b in sorted(sub['by_class'].items(), key=lambda kv: -kv[1]['cost']):
        types = ', '.join(f'{t} x{n}' for t, n in b['types'].items())
        out.append(f"  {cls:<20}{b['n']:>4}  ${b['cost']:>7.2f}  {types}" + (f"  ({b['unpriced']} unpriced)" if b['unpriced'] else ''))
    p = s['previous']
    out.append(f"previous {s['days']} days (since {p['since']}): main ${p['main_total']:.2f}, subagents ${p['subagents_total']:.2f}")
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--days', type=int, default=30)
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()
    s = collect(args.days)
    print(json.dumps(s) if args.json else text(s))


if __name__ == '__main__':
    main()
