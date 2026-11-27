"""Record a Claude Code transcript as a test fixture: the shape the consumption scan reads, with every text replaced.

  python3 tools/make_fixture.py <session.jsonl> <out-dir> [--project KEY]

Copies <session>.jsonl and <session>/subagents/*.jsonl to <out-dir>/<project key>/..., keeping only the rows
tools/consumption.py reads (api-request, assistant, the user rows with tool results, compact boundaries) and
in them only the fields it reads: type, timestamp, the message id, model and usage, tool_use blocks for Agent calls
(subagent_type and model kept, the description numbered, the prompt replaced by a stock prompt of the same class),
tool results reduced to the agent id they name, agentId and toolUseResult.agentId. Every other string becomes x's of
the same length (capped). Numbers, booleans and ids stay. Read the result before committing it.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import consumption  # noqa: E402

STOCK = {'code-explore': 'Find where the config file is parsed and report the function.',
         'fact-lookup': 'What is the default value of shared_buffers in PostgreSQL 17? Look up the docs.',
         'browser-flow': 'Open http://localhost:3000, sign in, click Save; report pass/fail per item.',
         'research-synthesis': 'Research three message queues and write up a report comparing them.',
         'code-change': 'Fix the failing test in the parser; run npm test until it passes.',
         'code-review': 'Review the diff for correctness.',
         'other': 'Do the task described in the notes.'}
KEEP = {'type', 'subtype', 'timestamp', 'model', 'id', 'uuid', 'parentUuid', 'sessionId', 'agentId', 'tool_use_id', 'name', 'role',
        'stop_reason', 'effort', 'isSidechain', 'subagent_type', 'service_tier'}
TYPES = {'api-request', 'assistant', 'user', 'system'}


def x(s, cap=40):
    return 'x' * min(len(s), cap)


def redact(v, key=None):
    if isinstance(v, str):
        return v if key in KEEP else x(v)
    if isinstance(v, list):
        return [redact(i) for i in v]
    if isinstance(v, dict):
        return {k: redact(w, k) for k, w in v.items()}
    return v


def agent_ref(item):
    """A tool result reduced to the agent id it names, in the form the scan's regexes read."""
    text = json.dumps(item.get('content'))
    for rx in consumption.AGENT_IDS:
        m = rx.search(text)
        if m:
            return f'{m.group(1)} (internal ID'
    return 'x'


def row(r, n):
    t = r.get('type')
    if t not in TYPES:
        return None
    out = {'type': t, 'timestamp': r.get('timestamp')}
    for k in ('agentId', 'isSidechain', 'uuid', 'parentUuid'):
        if k in r:
            out[k] = r[k]
    if t == 'api-request':
        eff = ((r.get('params') or {}).get('output_config') or {}).get('effort')
        out['params'] = {'output_config': {'effort': eff}} if eff else {}
        return out
    if t == 'system':
        if r.get('subtype') != 'compact_boundary':
            return None
        out['subtype'] = 'compact_boundary'
        return out
    m = r.get('message') or {}
    content = m.get('content')
    if t == 'assistant':
        items = []
        for it in content or [] if isinstance(content, list) else []:
            if not isinstance(it, dict):
                continue
            if it.get('type') == 'tool_use':
                inp = it.get('input') or {}
                if it.get('name') in ('Agent', 'Task'):
                    st = inp.get('subagent_type') or 'general-purpose'
                    n[0] += 1
                    new = {'subagent_type': st, 'description': f'task {n[0]}', 'prompt': STOCK[consumption.classify(st, inp.get('prompt'))]}
                    if inp.get('model'):
                        new['model'] = inp['model']
                    items.append({'type': 'tool_use', 'id': it.get('id'), 'name': it['name'], 'input': new})
                else:
                    items.append({'type': 'tool_use', 'id': it.get('id'), 'name': it.get('name'), 'input': {}})
        out['message'] = {'id': m.get('id'), 'model': m.get('model'), 'role': 'assistant', 'usage': m.get('usage'), 'content': items}
        return out
    # user: tool results (the agent they name, errors), else a placeholder
    if isinstance(content, list):
        items = []
        for it in content:
            if isinstance(it, dict) and it.get('type') == 'tool_result':
                new = {'type': 'tool_result', 'tool_use_id': it.get('tool_use_id'), 'content': agent_ref(it)}
                if it.get('is_error'):
                    new['is_error'] = True
                items.append(new)
        out['message'] = {'role': 'user', 'content': items}
    else:
        out['message'] = {'role': 'user', 'content': 'x'}
    tur = r.get('toolUseResult')
    if isinstance(tur, dict) and tur.get('agentId'):
        out['toolUseResult'] = {'agentId': tur['agentId']}
    return out


def record(src, dst):
    n = [0]
    rows = []
    for line in src.read_text(encoding='utf-8', errors='replace').splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        o = row(r, n)
        if o is not None:
            rows.append(json.dumps(o))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text('\n'.join(rows) + '\n', encoding='utf-8')
    return len(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('session', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--project', default=None, help='the project key folder name (default: the source folder name)')
    a = ap.parse_args()
    key = a.project or a.session.parent.name
    base = a.out / key
    print(f'{record(a.session, base / a.session.name)} rows -> {base / a.session.name}')
    for sub in sorted((a.session.with_suffix('') / 'subagents').glob('*.jsonl')):
        print(f'{record(sub, base / a.session.stem / "subagents" / sub.name)} rows -> {sub.name}')


if __name__ == '__main__':
    main()
