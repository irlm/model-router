"""Price the last N days of Agent calls under another routing: a candidate routing.json before `apply`, or the current one
against what the calls really ran on. Shadow mode before the fact: nothing is moved, nothing is written.

  python3 tools/replay.py [CANDIDATE.json] [--days 30] [--json]

For each class of call a family covers (tools/status.py CLASS_FAMILY), the calls' own tokens are priced, token for token, at
the rates of the model the candidate decides for that family (the same-work figure realized_savings uses: task size cancels
out; what a different model does with the same ask does not, which is why the family's regression verdict stands beside it).
A class whose candidate decision equals the model the calls ran on shows zero: the replay prices the model change alone.
Output: per class, the calls, what they cost, what they would have cost, and the difference; then the total.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'tools'))
import status  # noqa: E402
import consumption  # noqa: E402
import decide  # noqa: E402
import overrides  # noqa: E402


TIER_RANK = status.TIER_RANK


def decisions(routing):
    """family -> (model id, effort) of the routing's default, with the alias resolved to the catalog id."""
    out = {}
    for fam, rf in routing['families'].items():
        d = rf.get('default') or {}
        if d.get('model') and d['model'] != 'inherit':
            out[fam] = (decide.model_id(d['model']), d.get('effort'))
    return out


def regressed_families():
    """The families whose last regression check said REGRESSED, as status.collect lists them (name, last_check), from the
    newest ledger/regress-*.md; [] when there is none. The live router does not route such a family until a check passes."""
    reg = status.last_regress()
    return [{'name': fam, 'last_check': {'verdict': row['verdict']}} for fam, row in (reg or {}).get('rows', {}).items()]


def replay(usage, routing, families=None, ovr=None):
    """The window's calls under ROUTING through the live router's gate: rows per class, and the totals. A call is moved to
    the family's default only as the widget would move it: not when a risk word holds it (consumption.floor_word), not when
    the family's last check said REGRESSED (FAMILIES, status.collect's shape), not when it asked for the decided tier or a
    cheaper one; a project override (OVR, tools/overrides.py's shape) sends it to the override's model instead. 'held' counts
    the floored and regressed calls; a held call is priced at what it cost."""
    dec = decisions(routing)
    regressed = {f.get('name') for f in (families or []) if ((f.get('last_check') or {}).get('verdict') == 'REGRESSED')}
    rows = []
    for cls, fam in status.CLASS_FAMILY.items():
        calls = [c for c in usage['subagents']['calls'] if c.get('window') == 'cur' and c.get('class') == cls and c.get('cost') is not None]
        if not calls or fam not in dec:
            continue
        mid, eff = dec[fam]
        actual = under = 0.0
        moved = held = unpriced = 0
        for c in calls:
            o = ((ovr or {}).get(c.get('project') or '') or {}).get(cls) or {}
            target = decide.model_id(o['model']) if o.get('model') else mid
            is_held = fam in regressed or (not o and consumption.floor_word(c.get('prompt_text') or c.get('description'), fam) is not None)
            asked = c.get('model_asked')
            # An override decides the target whatever was asked (the live decideCall moves the call up as well as down); without one,
            # a call that asked for the decided tier or a cheaper one is left alone.
            cheap_asked = not o and bool(asked) and TIER_RANK.get(status.tier_of(decide.model_id(asked)), 99) <= TIER_RANK.get(status.tier_of(target), 99)
            if is_held or cheap_asked:
                price_under = c['cost']
            else:
                price_under = status.price_tokens(c.get('tok'), target)
                if price_under is None:
                    unpriced += 1
                    continue
            actual += c['cost']
            under += price_under
            held += is_held
            moved += (not is_held and not cheap_asked and status.tier_of(c.get('model') or '') != status.tier_of(target))
        rows.append({'class': cls, 'family': fam, 'decision': f'{mid} {eff}', 'calls': len(calls) - unpriced, 'moved': moved, 'held': held,
                     'actual': round(actual, 2), 'under': round(under, 2), 'saved': round(actual - under, 2), 'unpriced': unpriced})
    return {'rows': rows, 'actual': round(sum(r['actual'] for r in rows), 2), 'under': round(sum(r['under'] for r in rows), 2),
            'saved': round(sum(r['saved'] for r in rows), 2), 'days': usage['days'], 'since': usage['since']}


def text(r, label):
    out = [f"replay of the last {r['days']} days (since {r['since']}) under {label}: the calls' own tokens at the decided model's rates",
           f"{'class':<20}{'decision':<28}{'calls':>6}{'moved':>6}{'held':>6}{'actual':>9}{'under':>9}{'saved':>9}"]
    for x in r['rows']:
        out.append(f"{x['class']:<20}{x['decision']:<28}{x['calls']:>6}{x['moved']:>6}{x['held']:>6}{x['actual']:>9.2f}{x['under']:>9.2f}{x['saved']:>9.2f}"
                   + (f"  ({x['unpriced']} unpriced)" if x['unpriced'] else ''))
    if not r['rows']:
        out.append('  no call of a covered class in the window')
    out.append(f"{'total':<60}{r['actual']:>9.2f}{r['under']:>9.2f}{r['saved']:>9.2f}")
    out.append('moved: calls that ran on another tier than the decision (a positive saved is what the decision would have kept; what a different '
               'model does with the same ask is not in it: the regression verdict is); held: calls the live router would keep as asked '
               '(a risk word in the ask, or a family whose last check said REGRESSED), priced at what they cost')
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('candidate', nargs='?', help='a routing.json to price the window under (default: the current one)')
    ap.add_argument('--days', type=int, default=status.USAGE_DAYS)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    path = Path(a.candidate) if a.candidate else HERE / 'routing.json'
    routing = json.loads(path.read_text(encoding='utf-8'))
    usage = consumption.collect(a.days)
    r = replay(usage, routing, families=regressed_families(), ovr=overrides.read())
    r['routing'] = str(path)
    print(json.dumps(r, indent=1) if a.json else text(r, 'the current routing.json' if not a.candidate else str(path)))


if __name__ == '__main__':
    main()
