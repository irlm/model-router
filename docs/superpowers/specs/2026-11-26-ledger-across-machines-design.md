# The ledger across machines (design, 2026-11-26)

## Intent

Every machine keeps its own values: transcripts under `~/.claude/projects`, the change log, the routed log and the
overrides under `~/.claude/model-router`, and the monthly ledger is written from that machine's transcripts alone
(`ledger/usage-<date>.md`). Claude Code gives nothing across machines but the account-wide rate-limit windows. The
user asked whether the results can be aggregated, or each computer keeps its own, and whether a server is needed.

The answer this design implements: each computer keeps its own, named by host; git, which already carries the
ledger, is the sync; one tool sums the per-host entries and the pane shows the sum beside this machine's figures.
No server.

## Goals

- A ledger entry names the machine that wrote it; two machines never overwrite each other's entry for a date.
- The entry carries its numbers in a form a program reads (the Markdown body is for people).
- `python3 tools/aggregate.py` prints every machine's latest entry and the sum; the pane's consumption section
  shows the same when more than this machine has written one.
- The monthly self-written ledger stays per machine: machine B writes its own even when A wrote one yesterday.

## Non-goals and anti-goals

- No server, no sync beyond `git push` / `/router pull`.
- No reconciliation of the windows: each host's entry is its own last 30 days ending on its date; the sum says so.
- No per-project split across machines; no merging of the routed logs or the overrides (those stay per machine by
  design: a struggle learned on one machine is that machine's).
- Not a feature if it rewrites the existing `usage-<date>.md` files: they stay as they are.

## Constraints

- Python 3.9 on macOS, Windows and Linux; the widget's hooks tests in CI on Linux.
- The host name must be a safe file-name component on every OS.
- The ledger is written by `tools/ledger.py` from `/router ledger` (the pane's "Ledger now"), by the monthly timer
  on Linux and by the widget itself when the last one is a month old.

## Approaches considered

1. **Per-host file names plus a JSON sidecar, summed by a tool, git as the sync** (chosen). Smallest change; uses
   what exists; no new infrastructure. Costs one more file per entry.
2. Parse the Markdown bodies of the existing entries. No new file, but the text tables are a presentation and
   change with the tools; a parser of them breaks silently.
3. A server (or a shared folder) the machines post to. Answers "aggregate" fully, including live figures, but it is
   infrastructure the user has to run, and the ledger is monthly: git already moves a file a month.

## The design

- **Names.** `tools/ledger.py` writes `ledger/usage-<date>-<host>.md` and `ledger/usage-<date>-<host>.json`, with
  `host` the first label of `platform.node()`, lower-cased, runs of anything but `[a-z0-9]` replaced by `-`,
  stripped of leading and trailing `-`, `unknown` when empty. Old `usage-<date>.md` files are left alone.
- **The sidecar.** `{"host", "date", "claude", "days", "since", "main_total", "main_out_cost", "main_rows":
  [{"model", "effort", "msgs", "cost"}], "subagents_total", "subagent_calls", "by_class": {cls: {"n", "cost"}}}`,
  from one in-process `consumption.collect(30)` that also renders the Markdown's 30-day block (no second scan).
- **`tools/aggregate.py`.** `collect(today=None)` reads every `ledger/usage-*-*.json`, keeps the newest per host,
  and returns `{"hosts": [{host, date, claude, days, since, main_total, subagents_total, subagent_calls, stale}],
  "main_total", "subagents_total", "subagent_calls", "by_model": [{model, effort, msgs, cost}]}` with hosts sorted
  by host name, `by_model` summed over hosts and sorted by cost, `stale` true when the entry is older than 45 days
  (`status.ADVICE_LEDGER_DAYS + 10`). `text()` prints a header naming the window rule, one line per host, the sum
  and the by-model table; `main()` prints it (`--json` the dict). Returns `None` when no sidecar exists.
- **`tools/status.py`.** `last_usage()` returns the newest of this host's entries and the old undated-host entries
  (the advice and the self-written ledger stay per machine). The JSON gains `hosts` (the aggregate, or `null`).
- **The pane.** In the full consumption section, when `s.hosts` lists two or more hosts: one bold line
  `all machines (N; each its own 30 days ending on its ledger date): main $X · agents $Y in Z calls`, then one dim
  line per host `  <host>  <date>  main $  agents $  <calls> calls` with ` stale` appended when stale.
- **Docs.** README's ledger lines name the per-host files and the aggregate; CHANGELOG 0.34.0; the widget version.

## Left to the builder

Column widths; the test fixtures' host names; whether `aggregate.text()` prints the by-model table when there is
one host (my call: yes, the CLI is the same with one host or ten).
