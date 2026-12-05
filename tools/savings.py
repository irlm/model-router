#!/usr/bin/env python3
"""What this machine consumed month by month, and what the same tokens would have cost at the first month's
prices: the saving that has been reached, kept after the 30-day window has moved past it.

The pane's suggestions say what is still open ("up to $87 less"). That figure falls as the suggestions are
applied, so the better the routing works the less the pane has to show. This file keeps the other half:

  months  per calendar month of the person's own sessions (benchmark sessions left out): messages, the
          catalog cost, the tokens by kind, and their cost by kind. Kept in
          <config>/model-router/savings.json, so a month stays on record after Claude Code has deleted
          its transcripts (cleanupPeriodDays); a month is rewritten only by a scan that finds as many
          messages as the record has.
  saved   each month's tokens, kind by kind (input, output, cache read, cache write), at the baseline
          month's price per token of that kind, minus the same tokens at the month's own. The baseline
          is the first month with BASE_MSGS messages. Volume cancels out, and so does the cache share:
          what is left is the price of a token, which is the model mix. Fewer tokens for the same work
          (a lower effort, a smaller context) are not in it, so it is a floor on what changed.
  open    the suggestions' upper total, one row per day: the most it has been is the peak.

The scan reads every transcript (seconds), so it runs once a day; the pane reads the record.

  python3 tools/savings.py [--json] [--fresh]
"""
import argparse
import datetime
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / 'tools'))
sys.path.insert(0, str(HERE / 'catalog'))
sys.path.insert(0, str(HERE / 'bench/common'))
import claude_home  # noqa: E402
import local  # noqa: E402
import price  # noqa: E402
import usage_scan  # noqa: E402

KINDS = usage_scan.TOKENS
WRITE = 'cache_creation_input_tokens'
RATE = {'input_tokens': 'in', 'output_tokens': 'out', 'cache_read_input_tokens': 'cache_read', WRITE: 'write_1h'}
BASE_MSGS = 200      # a month with fewer messages is not a baseline: a few sessions on one model
OPEN_ROWS = 400


def state_file():
    return claude_home.config_dir() / 'model-router' / 'savings.json'


def load():
    try:
        d = json.loads(state_file().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        d = {}
    return {'months': d.get('months') or {}, 'open': d.get('open') or [], 'scanned': d.get('scanned')}


def save(d):
    try:
        state_file().parent.mkdir(parents=True, exist_ok=True)
        state_file().write_text(json.dumps(d, indent=1) + '\n', encoding='utf-8')
    except OSError:
        pass   # a record that cannot be written is rebuilt from the transcripts next time


def months_of(scan):
    """{month: {'msgs', 'cost', 'tok': {kind: n}, 'usd': {kind: $}}} of the interactive sessions with a priced model."""
    out = {}
    for (kind, _file, month, model), tok in scan['tok'].items():
        entry = price.model_entry(model)
        r = price.rates(entry) if entry else None
        if kind != 'interactive' or not month or r is None:
            continue
        m = out.setdefault(month, {'msgs': 0, 'cost': 0.0, 'tok': dict.fromkeys(KINDS, 0), 'usd': dict.fromkeys(KINDS, 0.0)})
        m['msgs'] += scan['msgs'][(kind, _file, month, model)]
        m['cost'] += scan['cost'][(kind, _file, month, model)]
        for k in KINDS:
            m['tok'][k] += tok[k]
            m['usd'][k] += tok[k] * r[RATE[k]]
    for m in out.values():   # the writes are what the month's cost leaves: their real lifetimes (5 min, 1 h), so the kinds add up to the cost
        m['usd'][WRITE] = max(0.0, m['cost'] - sum(v for k, v in m['usd'].items() if k != WRITE))
    return out


def refresh(today=None, fresh=False):
    """The record, with the months re-read from the transcripts when today's scan has not run."""
    today = today or datetime.date.today().isoformat()
    d = load()
    if d['scanned'] == today and not fresh:
        return d
    found = months_of(usage_scan.scan(claude_home.projects_dir(), local.skip_projects()))
    for month, m in found.items():
        if m['msgs'] >= (d['months'].get(month) or {}).get('msgs', 0):   # a month whose transcripts are gone keeps its record
            d['months'][month] = m
    d['scanned'] = today
    save(d)
    return d


def record_open(upto, spend, today=None):
    """Today's open saving (the suggestions' upper total) and the window's spend: one row per day, the day's last reading."""
    today = today or datetime.date.today().isoformat()
    d = load()
    row = {'date': today, 'upto': round(upto, 2), 'spend': round(spend, 2)}
    d['open'] = ([r for r in d['open'] if r.get('date') != today] + [row])[-OPEN_ROWS:]
    save(d)
    return d


def summary(d, today=None):
    """The record as the pane and the ledger show it: the months against the baseline, the total, the open saving's peak."""
    this_month = (today or datetime.date.today().isoformat())[:7]
    months = sorted(d['months'])
    base = next((m for m in months if d['months'][m]['msgs'] >= BASE_MSGS), None)
    rows, total = [], 0.0
    if base:
        b = d['months'][base]
        rate = {k: (b['usd'][k] / b['tok'][k]) if b['tok'][k] else None for k in KINDS}
        for m in months:
            if m < base:
                continue
            x = d['months'][m]
            toks = sum(x['tok'].values())
            # a kind the baseline never used is priced at the month's own rate: no difference claimed for it
            at_base = sum(x['tok'][k] * rate[k] if rate[k] is not None else x['usd'][k] for k in KINDS)
            saved = at_base - sum(x['usd'].values())
            total += saved if m != base else 0.0
            rows.append({'month': m, 'cost': round(x['cost'], 2), 'msgs': x['msgs'], 'per_msg': round(x['cost'] / x['msgs'], 4) if x['msgs'] else None,
                         'per_mtok': round(x['cost'] / toks * 1e6, 3) if toks else None, 'at_baseline': round(at_base, 2),
                         'saved': round(saved, 2) if m != base else None, 'partial': m == this_month})
    opens = [r for r in d['open'] if isinstance(r.get('upto'), (int, float))]
    peak = max(opens, key=lambda r: r['upto']) if opens else None
    s = {'baseline': base, 'months': rows, 'saved_total': round(total, 2),
         'open': {'now': opens[-1]['upto'], 'now_spend': opens[-1].get('spend'), 'peak': peak['upto'], 'peak_at': peak['date'],
                  'peak_spend': peak.get('spend'), 'since': opens[0]['date']} if opens else None}
    s['lines'] = lines(s)
    return s


def lines(s):
    """The record as text, for the status text, the ledger and the pane."""
    if not s['baseline']:
        return []
    out = [f"by month, your own sessions (catalog $; the record outlives the transcripts): the same tokens at {s['baseline']}'s price per token",
           f"  {'month':<9}{'spent':>8}{'msgs':>7}{'$/msg':>8}{'$/Mtok':>8}{'at ' + s['baseline']:>12}{'difference':>14}"]
    for r in s['months']:
        diff = 'baseline' if r['saved'] is None else f"{'saved' if r['saved'] >= 0 else 'dearer'} ${abs(r['saved']):.0f}"
        out.append(f"  {r['month']:<9}{'$%.0f' % r['cost']:>8}{r['msgs']:>7}{'%.3f' % (r['per_msg'] or 0):>8}{'%.2f' % (r['per_mtok'] or 0):>8}{'$%.0f' % r['at_baseline']:>12}{diff:>14}"
                   + (' (month so far)' if r['partial'] else ''))
    t = s['saved_total']
    if len(s['months']) > 1:
        out.append(f"  since {s['baseline']}: {'$%.0f less' % t if t >= 0 else '$%.0f more' % -t} than the same tokens at {s['baseline']}'s prices "
                   "(the price of a token: the model mix; fewer tokens for the same work are not counted, so a floor)")
    o = s['open']
    if o:
        fell = o['peak'] - o['now']
        out.append(f"  still open: up to ${o['now']:.0f} of the last 30 days' ${o['now_spend'] or 0:.0f}"
                   + (f"; the most it has been: ${o['peak']:.0f} on {o['peak_at']} (${fell:.0f} of it is closed or no longer spent)" if fell >= 1 else '')
                   + f"; recorded daily since {o['since']}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--fresh', action='store_true', help='scan the transcripts now, whatever today\'s record says')
    a = ap.parse_args(argv)
    s = summary(refresh(fresh=a.fresh))
    print(json.dumps(s, indent=1) if a.json else '\n'.join(s['lines']) or f'no month with {BASE_MSGS} messages yet: nothing to compare')


if __name__ == '__main__':
    main()
