# The Ledger Across Machines Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Each machine's monthly ledger is named by host and carries a JSON sidecar; `tools/aggregate.py` sums the newest entry of every host and the pane shows the sum.

**Architecture:** `tools/ledger.py` calls `consumption.collect(30)` once and writes `ledger/usage-<date>-<host>.md` plus `.json`; `tools/aggregate.py` reads the sidecars; `tools/status.py` keeps `ledger.usage_last` per host and adds `hosts`; the widget renders `s.hosts` under the consumption section. Git carries the files between machines (`/router ledger` pushes, `/router pull` pulls).

**Tech Stack:** Python 3.9 (unittest), the widget's TSX hooks (`claude plugin test mod`).

**Spec:** `docs/superpowers/specs/2026-11-26-ledger-across-machines-design.md`

## Global Constraints

- Python 3.9 on macOS, Windows and Linux; widget tests run in CI on Linux.
- Host slug: first label of `platform.node()`, lower-cased, runs of anything but `[a-z0-9]` → `-`, stripped of leading/trailing `-`, `unknown` when empty.
- Existing `ledger/usage-<date>.md` files are left untouched; they count as this host's for `last_usage()`.
- Stale: an entry older than `status.ADVICE_LEDGER_DAYS + 10` (45) days.
- Widget version 0.34.0 in `mod/.claude-plugin/plugin.json`, `WIDGET_VERSION`, and the newest `CHANGELOG.md` entry (`python3 tools/release.py --check` passes).

## Review Focus

1. A host name with dots, spaces or uppercase (`Igor's MacBook.local`) must give one safe slug on every OS → Task 1 test.
2. Two sidecars for one host: only the newest counts, the older is not double-summed → Task 2 test.
3. A sidecar that does not parse (truncated commit) is skipped, the aggregate still prints → Task 2 test.
4. Machine B must still auto-write its monthly ledger when machine A wrote one this week → Task 3 test (`last_usage` ignores other hosts).
5. One host only: the pane shows no all-machines lines (nothing to aggregate) → Task 4 test.

---

### Task 1: Per-host ledger entry with a JSON sidecar

**Files:**
- Modify: `tools/ledger.py`
- Create: `tools/test_ledger.py`

**Interfaces:**
- Produces: `host_slug(name: str) -> str`; `sidecar(host: str, date: str, claude: str | None, usage: dict) -> dict` with keys `host, date, claude, days, since, main_total, main_out_cost, main_rows[{model, effort, msgs, cost}], subagents_total, subagent_calls, by_class{cls: {n, cost}}`; `body(today, claude, scan_text, usage) -> str` (the Markdown, its 30-day block from `consumption.text(usage)`); `main()` writes `ledger/usage-<date>-<host>.md` and `.json`, `--stdout` prints the Markdown only.

- [ ] **Step 1: Write the failing tests** in `tools/test_ledger.py` (`sys.path` to `tools`, `import ledger`):

```python
def test_host_slug_is_a_safe_file_name_on_every_os(self):
    self.assertEqual(ledger.host_slug("Igor's MacBook.local"), 'igor-s-macbook')
    self.assertEqual(ledger.host_slug('DESKTOP-ABC123'), 'desktop-abc123')
    self.assertEqual(ledger.host_slug(''), 'unknown')

def test_the_sidecar_carries_the_window_numbers(self):
    s = ledger.sidecar('mac', '2026-11-26', '2.1.331', USAGE)   # USAGE: a consumption.collect-shaped dict with 2 main rows, 3 calls, 2 classes
    self.assertEqual((s['host'], s['date'], s['claude'], s['days'], s['since']), ('mac', '2026-11-26', '2.1.331', 30, '2026-10-27'))
    self.assertEqual(s['main_rows'][0], {'model': 'claude-fable-5-1', 'effort': 'high', 'msgs': 10, 'cost': 12.5})
    self.assertEqual(s['subagent_calls'], 3)
    self.assertEqual(s['by_class'], {'fact-lookup': {'n': 2, 'cost': 0.5}, 'other': {'n': 1, 'cost': 0.25}})
    json.dumps(s)   # serialisable

def test_main_writes_the_entry_and_its_sidecar_named_by_host(self):
    # tempdir as ledger.HERE; patch ledger.platform.node -> 'Mac.local', ledger.run_scan -> 'files 1\n', ledger.consumption.collect -> USAGE, ledger.claude_version -> '2.1.331'
    ledger.main([])
    self.assertEqual(sorted(p.name for p in (Path(d) / 'ledger').iterdir()), ['usage-<today>-mac.json', 'usage-<today>-mac.md'])
    md = (Path(d) / 'ledger' / f'usage-{today}-mac.md').read_text()
    self.assertIn('# Usage ledger, ' + today + ' (mac)', md)
    self.assertIn('consumption, last 30 days', md)
    self.assertEqual(json.loads((Path(d) / 'ledger' / f'usage-{today}-mac.json').read_text())['host'], 'mac')
```

- [ ] **Step 2: Run** `python3 -m unittest tools.test_ledger -v` (from the repo root, or `cd tools && python3 -m unittest test_ledger`). Expected: FAIL, `module 'ledger' has no attribute 'host_slug'`.

- [ ] **Step 3: Implement** in `tools/ledger.py`: `host_slug`, `sidecar`, `body`, `run_scan() -> str` (the `usage_scan.py` subprocess, exits on failure), `main(argv=None)`. `main` imports `consumption` (same `sys.path`) and calls `consumption.collect(30)` once; the Markdown title becomes `# Usage ledger, <date> (<host>)`. Commit path unchanged except it adds both files.

- [ ] **Step 4: Run** the test again. Expected: PASS 3/3. Then `python3 -m unittest discover -s tools -p 'test_*.py'`. Expected: OK.

- [ ] **Step 5: Commit** `tools/ledger.py tools/test_ledger.py` — "ledger: the entry named by host, with a JSON sidecar of the window's numbers".

### Task 2: `tools/aggregate.py`

**Files:**
- Create: `tools/aggregate.py`, `tools/test_aggregate.py`

**Interfaces:**
- Consumes: the sidecar shape from Task 1.
- Produces: `collect(today: datetime.date | None = None) -> dict | None` = `{'hosts': [{host, date, claude, days, since, main_total, subagents_total, subagent_calls, stale}], 'main_total', 'subagents_total', 'subagent_calls', 'by_model': [{model, effort, msgs, cost}]}` (hosts sorted by name; `by_model` summed across hosts, sorted by cost desc; `None` with no sidecar); `text(a: dict) -> str`; `main(argv=None)` (`--json`). `HERE` = repo root, patchable.

- [ ] **Step 1: Write the failing tests** in `tools/test_aggregate.py` (a tempdir as `aggregate.HERE` with `ledger/` holding sidecars written by the test):

```python
def test_newest_per_host_summed_and_stale_marked(self):
    # mac: 2026-11-01 (main 10, sub 1, 2 calls) and 2026-11-20 (main 20, sub 2, 3 calls); win: 2026-09-30 (main 5, sub 0.5, 1 call)
    a = aggregate.collect(today=datetime.date(2026, 11, 26))
    self.assertEqual([h['host'] for h in a['hosts']], ['mac', 'win'])
    self.assertEqual(a['hosts'][0]['date'], '2026-11-20')
    self.assertEqual((a['main_total'], a['subagents_total'], a['subagent_calls']), (25.0, 2.5, 4))
    self.assertEqual([h['stale'] for h in a['hosts']], [False, True])

def test_by_model_sums_the_same_row_across_hosts(self):
    # mac rows: fable high 10 msgs $20; win rows: fable high 5 msgs $5, haiku low 3 msgs $0.1
    self.assertEqual(a['by_model'][0], {'model': 'claude-fable-5-1', 'effort': 'high', 'msgs': 15, 'cost': 25.0})

def test_a_broken_sidecar_is_skipped(self):
    # write 'usage-2026-11-21-mac.json' as '{"host": "mac", "da' then collect: hosts == ['mac'] from the intact file, text() still returns a string
def test_nothing_to_aggregate(self):
    self.assertIsNone(aggregate.collect())
def test_text_names_the_window_rule_and_each_host(self):
    t = aggregate.text(a)
    self.assertIn('each host: its own 30 days ending on its ledger date', t)
    self.assertIn('win', t); self.assertIn('stale', t)
```

- [ ] **Step 2: Run** `python3 -m unittest tools.test_aggregate -v`. Expected: FAIL, `No module named 'aggregate'`.
- [ ] **Step 3: Implement** `tools/aggregate.py`; stale from `status.ADVICE_LEDGER_DAYS + 10` (import status). Sidecar glob: `ledger/usage-*-*.json`; a file whose `json.loads` raises or lacks `host`/`date` is skipped.
- [ ] **Step 4: Run** the tests. Expected: PASS 5/5. Discover suite OK.
- [ ] **Step 5: Commit** — "aggregate: every machine's newest ledger entry summed, by host and by model".

### Task 3: `status.py` per-host `usage_last` and the `hosts` key

**Files:**
- Modify: `tools/status.py:251-253` (`last_usage`), `tools/status.py:1097` (the JSON), `tools/status.py:1146` (text).
- Test: `tools/test_status.py`

**Interfaces:**
- Consumes: `ledger.host_slug`, `aggregate.collect`.
- Produces: `last_usage(host: str | None = None) -> str | None` (host defaults to this machine's slug; matches `usage-<date>.md` and `usage-<date>-<host>.md` only); status JSON `hosts: dict | None`.

- [ ] **Step 1: Write the failing tests** (a tempdir as `status.HERE` with `ledger/usage-2026-10-01.md`, `ledger/usage-2026-11-20-other.md`, `ledger/usage-2026-11-05-mac.md`):

```python
def test_last_usage_is_this_hosts_newest_and_the_undated_host_files(self):
    self.assertEqual(status.last_usage('mac'), '2026-11-05')
    self.assertEqual(status.last_usage('fresh'), '2026-10-01')   # another machine's entry does not silence this one's monthly write
def test_the_status_json_carries_the_aggregate(self):
    # collect() with the usual fixtures and a sidecar in ledger/: s['hosts']['hosts'][0]['host'] == 'mac'; with no sidecar: s['hosts'] is None
```

- [ ] **Step 2: Run** `python3 -m unittest tools.test_status -k last_usage -k aggregate -v`. Expected: FAIL (`last_usage() takes 0 positional arguments`).
- [ ] **Step 3: Implement**; the text summary's ledger line gains ` · N machines` when `hosts` has 2 or more.
- [ ] **Step 4: Run** the tests, then discover. Expected: PASS, OK.
- [ ] **Step 5: Commit** — "status: the ledger date per host; the aggregate in the JSON".

### Task 4: The pane's all-machines lines, docs, version 0.34.0

**Files:**
- Modify: `mod/types/index.d.ts` (`hosts?: Hosts` on `StatusJson`; `export type Hosts = {...}` as Task 2's dict), `mod/hooks/register.tsx` (consumption section after the by-class lines; `WIDGET_VERSION = '0.34.0'`), `mod/tests/router.test.tsx` or a new `mod/tests/hosts.test.tsx`, `mod/.claude-plugin/plugin.json`, `CHANGELOG.md`, `README.md` (lines 211, 263, 347, 351 area).

- [ ] **Step 1: Write the failing test**: a status with `hosts: { hosts: [{host:'mac', date:'2026-11-20', claude:'2.1.331', days:30, since:'2026-10-21', main_total:20, subagents_total:2, subagent_calls:3, stale:false}, {host:'win', date:'2026-09-30', ..., main_total:5, subagents_total:0.5, subagent_calls:1, stale:true}], main_total:25, subagents_total:2.5, subagent_calls:4, by_model:[] }`; the full pane (`router open` with details, as the existing consumption test does) contains `all machines (2; each its own 30 days ending on its ledger date): main $25 · agents $2.50 in 4 calls` and `  win  2026-09-30  main $5 · agents $0.50  1 calls  stale`; with one host the pane does not contain `all machines`.
- [ ] **Step 2: Run** `claude plugin test mod`. Expected: the new test FAILS, the rest pass.
- [ ] **Step 3: Implement** the lines (bold header, dim host lines) in the `if (u && full)` block.
- [ ] **Step 4: Run** `claude plugin test mod`. Expected: all pass.
- [ ] **Step 5: Docs and version**: CHANGELOG `## 0.34.0 — 2026-11-26` (the per-host entry and sidecar, aggregate.py, the pane lines, the per-host monthly write); plugin.json and `WIDGET_VERSION` 0.34.0; README: the ledger file names, `tools/aggregate.py` in the tools list, one paragraph "Across machines" (git is the sync; `/router ledger` on each, `/router pull` to read). Run `python3 tools/release.py --check`. Expected: `v0.34.0: ready to tag`.
- [ ] **Step 6: Commit** — "widget 0.34.0: the ledger across machines ...".
