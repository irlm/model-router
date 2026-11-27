# Review pass 2026-11-26 fixes, in parallel lanes

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the confirmed defects of `docs/reviews/2026-11-26-pass.md` as widget 0.33.0, with the work split into six lanes that run at the same time without touching the same regions.

**Architecture:** One serial pre-flight (task 0) makes the two single test files extensible, then six lanes run in parallel, each in its own git worktree on a branch off `pass-2026-11-26` (superpowers:using-git-worktrees), each owning a disjoint set of files or, inside `mod/hooks/register.tsx` and `tools/status.py`, a disjoint set of functions. One serial integration (task 9) merges the lanes, resolves the two known adjacencies, and releases.

**Tech Stack:** TypeScript widget on the Claude Code mod API (`claude plugin test mod`, `claude-code/testing`), Python 3.10+ tools (`unittest`), git worktrees.

**Spec:** `docs/reviews/2026-11-26-pass.md` (section numbers below refer to it).

## Global Constraints

- Nothing moves a call up or down except through the gate of task A1; "an unmeasured call is never moved down" (mod/README.md) holds on every path.
- Prices come from `catalog/models.json` by exact model id; no tier substring table decides a dollar figure.
- The classifier keyword lists exist once per language and are kept equal by `tools/test_classify.py`; matching is on word boundaries.
- Widget version `mod/.claude-plugin/plugin.json` becomes `0.33.0` only in task 9; lanes do not touch CHANGELOG.md, GAPS.md, plugin.json version or README claims.
- Each lane adds tests in its own file (`mod/tests/<lane>.test.tsx`, `tools/test_<lane>.py`); nothing is appended to `mod/tests/router.test.tsx` or `tools/test_status.py` except by task 0 and lane F.
- Commits: one per task, messages in the repository's prose style, ending with the attribution line the session gives.

## Lane ownership (the parallel contract)

| Lane | Branch | Owns |
|---|---|---|
| A gate | `pass/a-gate` | `register.tsx`: `decideCall` and everything from it to the end of the `on('tool.call', { tool: 'Agent' })` handler (hard line, shadow, escalation), the `turn.start` main-effort branch, `readLimits`; `mod/tests/gate.test.tsx` |
| B prices | `pass/b-prices` | `register.tsx`: `CACHE_READ`, `PRICES`, `priceOf`, `cacheRate`, `turnCost`, `wouldSave`, the pane's routed line (~419), the `/router routing` and `/router effort` replies; `tools/status.py`: `OPUS_OVER_FABLE`, `variant_of`, `evidence_of`, the tier suggestion in `suggest`, `collect`'s `catalog` key; `decide.py` (new `model_id`), `regress.py`, `tools/ledger.py`; `mod/tests/prices.test.tsx`, `tools/test_prices.py` |
| C classifier | `pass/c-classify` | `tools/consumption.py` lines 36-81 (lists, `classify`) plus new `RISK`, `FLOORED`, `gate_call`; `tools/replay.py` (`replay`, not `decisions`); `register.tsx` lines 1375-1460 (lists, `matchFamily`, `FAMILY_CLASS`, `classOf`); `tools/test_classify.py`, `mod/tests/classify.test.tsx` |
| D numbers | `pass/d-numbers` | `tools/consumption.py` `local_day`, `collect` (from line 152), `tools/changes.py`; `tools/status.py` `realized_savings` (and its inner functions), `verdicts`, `slots`, the `lookups` and `explore` suggestions in `suggest`; `tools/test_numbers.py` |
| E environment | `pass/e-env` | `tools/status.py` `install_state` and the `advice` list, `agents_state`; `apply_agents.py`; `ROUTING.md`; `mod/README.md`; `results/prefix/`; `tools/test_env.py` |
| F fixtures | `pass/f-fixtures` | `tools/fixtures/`, new `tools/make_fixture.py`, `tools/usage_scan.py`, `tools/upgrade.py`, `tools/update.py`, `tools/test_status.py` (the stderr fix only), `.github/workflows/tests.yml`, `tools/test_fixtures.py` |

Known adjacencies, resolved in task 9: `replay.py:31` (`decisions`) takes B's `decide.model_id`; C's `classOf` and A's `decideCall` are neighbours in `register.tsx`; D's `verdicts` and B's tier suggestion are neighbours in `status.py`.

## Review Focus

Inputs the spec implies that no lane's tests would exercise unless added; each is pinned to the owning task below.

1. An Agent call whose agent file pins haiku, at 96% of a window: must run with no question (A2).
2. A routed call on `claude-opus-5` (not 5-5): monitor cost must use 5/25/0.5 (B1).
3. "Research the prefix cache behaviour and write up findings": research-synthesis, not code-change (C1).
4. A `/router mark effort low` with no model change, 100 messages each side: the realized saving is the per-message delta, not 0 (D2).
5. A transcript with the same `message.id` on three rows carrying rising `output_tokens`: counted once, at the last output (F2).

---

## Task 0: Pre-flight (serial, on `pass-2026-11-26`)

**Files:**
- Create: `mod/tests/helpers.tsx`
- Modify: `mod/tests/router.test.tsx` (move lines 1-49, 423-427, 1163-1330's helpers: `STATUS`, `PANE`, `RUN`, `settled`, `spawnOf`, `spawnSeen`, `CUSTOM_MOCKS`, `FIXES`, and the `On` type; import them back)
- Modify: `.github/workflows/tests.yml` (the `Data side` step)

**Interfaces:**
- Produces: `mod/tests/helpers.tsx` exporting `STATUS, PANE, RUN, settled, spawnOf, spawnSeen, CUSTOM_MOCKS, FIXES` and type `On`, same signatures as today.
- Produces: CI runs `python -m unittest discover -s tools -p 'test_*.py' -t .` so every lane's `tools/test_<lane>.py` runs.

- [ ] **Step 1:** `git checkout -b pass-2026-11-26 master`.
- [ ] **Step 2:** Create `mod/tests/helpers.tsx` with the moved helpers; `router.test.tsx` imports them. No test body changes.
- [ ] **Step 3:** Run `claude plugin test mod`. Expected: `44 pass`, and the summary says `across 2 files` or still 44 with the helper file skipped. If the harness refuses a second file or the import, stop: the fallback contract is that each lane appends its tests at the end of `router.test.tsx` between `// ---- lane X` markers and task 9 resolves the appends.
- [ ] **Step 4:** Add `mod/tests/smoke.test.tsx` with one test importing `STATUS` from `./helpers` and asserting `STATUS.claude === '2.1.316'`. Run `claude plugin test mod`. Expected: `45 pass`. Delete the smoke file.
- [ ] **Step 5:** CI: replace `python tools/test_status.py` with `python -m unittest discover -s tools -p 'test_*.py' -t .`; run it locally. Expected: `Ran 59 tests ... OK`.
- [ ] **Step 6:** Commit: "pass 2026-11-26: test helpers in their own file, tools tests discovered by pattern".
- [ ] **Step 7:** Create the six worktrees from this commit (superpowers:using-git-worktrees), branches as in the lane table.

---

## Lane A: one gate for every path that moves a call

### Task A1: `blockedBy` and the escalation step up behind it

**Files:**
- Modify: `mod/hooks/register.tsx` `decideCall` (~1483-1500) and the escalation block (~2010-2049)
- Test: `mod/tests/gate.test.tsx`

**Interfaces:**
- Produces: `const blockedBy = (s: StatusJson, agent: string, prompt: string, family: string | null): { reason: 'override'; model: string; effort: string } | { reason: 'regressed' } | { reason: 'floor'; word: string } | null` in register.tsx, checked in that order; `decideCall` calls it and keeps its return shape.
- The escalation branch: before computing `su`, `const b = blockedBy(s.json, agent, e.prompt, fam)`; on `floor` or `regressed` log `decision: 'floor'` / `'kept'` with `to: 'as asked'` and return `next(e)`; on `override` route to the override's model and effort as `decideCall` would.

- [ ] **Step 1: Write the failing tests** in `gate.test.tsx` (helpers from `./helpers`; `FIXES` family with `step_up: { model: 'sonnet', effort: 'low', rate: '24/24', cost_per_success: 0.097 }`):

```ts
test('a standing escalation does not move a floored fix: the step up is held by the risk floor', ...)
  // a routed fix ends without tests (as router.test.tsx does), then
  // tool.call { prompt: 'Fix the failing test in the payments migration; run npm test until it passes.' }
  expect(spawnSeen(seen)?.model).toBeUndefined()
  expect(text).toContain('[repo_fix] floor  fix the payments migration')
test('a standing escalation does not route a REGRESSED family', ...)  // FIXES with last_check { verdict: 'REGRESSED' }: model undefined, no 'step up' in the log
test('a standing escalation honours the project override', ...)      // overrides { [projectKey]: { 'code-change': { model: 'opus', effort: 'low' } } }: spawn model 'opus'
```

- [ ] **Step 2:** Run `claude plugin test mod`. Expected: the three FAIL (spawn model is `sonnet`).
- [ ] **Step 3:** Implement `blockedBy`; refactor `decideCall` to use it; gate the escalation branch.
- [ ] **Step 4:** Run `claude plugin test mod`. Expected: all pass, 44 of the old ones included.
- [ ] **Step 5:** Commit: "widget: the escalation step up goes through the same gate as a routing (floor, REGRESSED, override)".

### Task A2: the hard line asks about what would run unmeasured

**Files:**
- Modify: `register.tsx` hard-line branch (~1991-2009)
- Test: `mod/tests/gate.test.tsx`

**Interfaces:**
- The condition becomes: `pressureHard > 0 && worstNow >= pressureHard && !wouldRoute && !pinnedCheap`, where `wouldRoute = decideCall(...) !== null || (fam && escalationOf(lv, fam, now) && stepUpOf(fam))`, and `pinnedCheap = TIER[e.model] === 0 || (s.json.agents.routed.find(r => r.name === agent)?.have ?? '').startsWith('haiku')`. Overrides are applied by `decideCall` before this (so the branch moves below the override check).

- [ ] **Step 1: Failing tests:** `pressureHard: 95`, a usage mock at 96%:
  - an Agent call whose prompt reads as `research_synthesis` with no decided family: `$.ui.ask` is called (`seen` has an `ask` row).
  - an Agent call to an agent whose `have` is `haiku low`: no `ask` row, spawn proceeds. (Review Focus 1)
  - an `other` call with an override on `other`: no `ask` row, spawn model is the override's.
- [ ] **Step 2:** Run; expected FAIL on the first (fam non-null, no ask) and third.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run; expected PASS.
- [ ] **Step 5:** Commit: "widget: the hard line asks about every call that would run unmeasured, not about calls with no family word".

### Task A3: pressure state follows the readings

**Files:**
- Modify: `register.tsx` `readLimits` (~1137-1153) and the Agent handler's first lines
- Test: `mod/tests/gate.test.tsx`

**Interfaces:**
- `readLimits` catch: `worstNow = 0; if (pressureOn) { pressureOn = false; $.ui.toast('router: the rate-limit windows could not be read; your own modes again') }`.
- The Agent handler calls `await readLimits($)` before the hard-line test when `pressureHard > 0 || pressure > 0`.

- [ ] **Step 1: Failing tests:** usage mock returns 96% once then throws: second Agent call has no `ask` row and `/router check` shows no "auto under window pressure"; usage mock at 96% set between two Agent calls in one turn: the second is asked.
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run; PASS.
- [ ] **Step 5:** Commit: "widget: pressure resets when the windows cannot be read and is re-read before a hard-line decision".

### Task A4: shadow mode and main-session effort through the gate

**Files:**
- Modify: `register.tsx` shadow branch (~1981-1990), `turn.start` effort branch (~1873-1877)
- Test: `mod/tests/gate.test.tsx`

**Interfaces:**
- Shadow: compute `b = blockedBy(...)` and the standing escalation first; log `decision: 'shadow'` with `to: 'as asked (floor)'`, `'as asked (regressed)'`, `'as asked (escalated)'` or the routed target; the pane's shadow count counts all of them.
- `turn.start`: lower effort only when `blockedBy(s.json, '', e.text, f.name) === null`.

- [ ] **Step 1: Failing tests:** shadow mode with a floored fix: the log row exists and says `as asked (floor)`; shadow with a standing escalation: `as asked (escalated)`; `mainEffort: auto`, turn text "fix the payment migration and run pytest": the turn's effort is the session's (the `$effort` mock row absent).
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run; PASS.
- [ ] **Step 5:** Commit: "widget: shadow mode and main-session effort obey the gate".

### Task A5: the sequence test

- [ ] **Step 1:** One test in `gate.test.tsx`: a routed fix fails (tool result `isError`), then a floored prompt (held), then the family's `last_check` set REGRESSED via a new status (as asked, no step up), then status back to ok and a step-up call re-issued within 10 min (rung 2: as asked), then 31 minutes later a plain fix (routed to haiku). Assert the spawn model and the log row at each step.
- [ ] **Step 2:** Run; PASS (it documents the order; if it fails, the fix belongs to A1-A4). Commit: "widget: the order of the gate, pinned".

---

## Lane B: prices once, by exact id; the pane's numbers

### Task B1: the catalog's rates reach the widget

**Files:**
- Modify: `tools/status.py` `collect` (the `catalog` key), `register.tsx` `CACHE_READ`, `PRICES`, `priceOf`, `cacheRate`, `turnCost`; the `StatusJson` type (search `StatusJson` in register.tsx)
- Test: `tools/test_prices.py`, `mod/tests/prices.test.tsx`

**Interfaces:**
- Produces: `status.collect()['catalog']['prices']: dict[str, {'in': float, 'out': float, 'read': float | None, 'write_5m': float, 'write_1h': float}]` for every Anthropic id in `catalog/models.json`, from `price.py`'s fields (`input_per_mtok`, `output_per_mtok`, `cache_read_per_mtok`, `cache_write_multipliers`).
- Produces: `priceOf(model: string): { in: number; out: number; read: number; write: number; exact: boolean }` reads `statusNow?.catalog.prices[model]` first (exact id), then the longest key of `prices` the id starts with, then the existing tier table with `exact: false`. `cacheRate(model) = priceOf(model).read`. `CACHE_READ` is deleted. `write` stays the 1h figure unless the engine's `usage` carries a 5m/1h split (check `mod/types/index.d.ts`; if it does, split as `status.py:761` does).

- [ ] **Step 1: Failing tests:**
  - `tools/test_prices.py::test_catalog_prices_exported`: `collect()`-free: call the helper that builds the key (`status.catalog_prices(catalog)`) on the real catalog; assert `['claude-opus-5']['in'] == 5.0`, `['claude-haiku-4-5-20251001']['out'] == 5.0`, `['claude-fable-5']['read'] == 1.0`.
  - `prices.test.tsx`: STATUS with `catalog.prices` holding `claude-opus-5: {in: 5, out: 25, read: 0.5, ...}`; a subagent turn on `claude-opus-5` with 1M input tokens: the monitor's cost line shows `$5.00`, not `$4.00`. (Review Focus 2)
- [ ] **Step 2:** Run both; FAIL. **Step 3:** Implement `catalog_prices(catalog) -> dict` in status.py and the widget side. **Step 4:** Run; PASS.
- [ ] **Step 5:** Commit: "prices once: the widget reads the catalog's rates by exact id from the status JSON".

### Task B2: one alias resolver and a tier ratio that knows Fable 5.2

**Files:**
- Modify: `decide.py` (new function), `tools/status.py` `evidence_of`, `OPUS_OVER_FABLE`, the tier suggestion in `suggest`, `variant_of`; `regress.py` (`ID_FOR`, `variant_of`, `binom_tail`, the version regex); `tools/ledger.py:21`
- Test: `tools/test_prices.py`

**Interfaces:**
- Produces: `decide.model_id(name: str) -> str` (alias to catalog id via `ALIAS`, an id unchanged); `status.evidence_of` and `regress.py` use it. `replay.py:31` is switched in task 9.
- Produces: `status.OPUS_OVER_FABLE_TOKENS = (0.925, 1.0)` (the measured cost ratio 0.37-0.40 divided by the 0.40 list-price ratio of Opus 5.5 to Fable 5.1) and `status.tier_saving(fable_id: str, catalog) -> tuple[float, float]` = `1 - t * price(opus-5-5).in / price(fable_id).in` for `t` in the tokens ratio. The tier suggestion uses it per Fable id in the window and no longer hard-codes `claude-fable-5-1`.
- `regress.py` imports `status.variant_of`, `status.binom_tail`, `status.claude_version`; `ledger.py` imports `status.claude_version`. The three copies are deleted.

- [ ] **Step 1: Failing tests:** `test_model_id`: `decide.model_id('fable') == 'claude-fable-5-1'`, `decide.model_id('claude-fable-5-2') == 'claude-fable-5-2'`; `test_tier_saving`: `tier_saving('claude-fable-5-1', CAT) == (0.6, 0.63)` within 0.005 and `tier_saving('claude-fable-5-2', CAT) == (0.5, 0.5375)` within 0.005; `test_tier_suggestion_on_fable_5_2`: a usage dict with $100 on `claude-fable-5-2`: the suggestion's `saving` is `[50, 54]`, not `[60, 63]`.
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run `python -m unittest discover -s tools -p 'test_*.py' -t .` and `python3 regress.py --help`; PASS.
- [ ] **Step 5:** Commit: "one alias resolver; the tier saving priced per Fable id; regress and ledger share status's helpers".

### Task B3: the pane's numbers agree with the status line

**Files:**
- Modify: `register.tsx` the pane's routed line (~419), `wouldSave` (~1047), the `/router routing` reply (~1785), the `/router effort` reply (~1776)
- Test: `mod/tests/prices.test.tsx`

**Interfaces:**
- The pane line uses `routedCount(seen)` and adds `${escalated} escalated` when non-zero.
- `wouldSave` per turn: `(t.out * priceOf(t.model).out / 1e6) * (1 - to / from)`.
- `/router routing banana` replies `routing: ask|auto|shadow|off` and clears nothing; `/router effort banana` replies `effort: advise|auto|off`.

- [ ] **Step 1: Failing tests:** an escalated row: pane says `0 routed, ... 1 escalated` and the status line's `routed` is 0; advise mode, one turn at xhigh with 1M output tokens on sonnet: the estimate is `$2.91` (1 - 1/1.41 of $10), not `$4.10`; `/router routing banana` text contains `routing: ask|auto|shadow|off` and not `cleared`.
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run; PASS.
- [ ] **Step 5:** Commit: "widget: one routed count, the advise estimate on the tokens it has, the bad-argument replies".

---

## Lane C: one classifier, word boundaries, code before lookup

### Task C1: the Python classifier

**Files:**
- Modify: `tools/consumption.py` lines 36-81
- Test: `tools/test_classify.py`

**Interfaces:**
- Produces: lists become tuples of phrases matched by `_phrase(p: str) -> re.Pattern` = `\b` + escaped phrase + `\b` (compiled once into `LOOKUP_RE` etc.); `classify(subagent_type, prompt) -> str` keeps its name and return values.
- Order after the type rules and ORCHESTRATE: `RUNNER and CODE -> 'code-change'`; `CODE -> 'code-change'`; `BROWSER >= 2 -> 'browser-flow'`; `LOOKUP (short, no CODEREF, no file) -> 'fact-lookup'`; `SYNTHESIS -> 'research-synthesis'`; else `'other'`.
- Additions: `LOOKUP += ('which release', 'when was', 'released', 'docs for')`; `CODE += ('write a test', 'write a unit test', 'add a test')`; `CODEREF += ('we use', 'this project', 'this monorepo', 'our own', 'in apps/')`; `FILE_RE` adds `md|sh|txt|php`.
- Produces: `RISK: tuple[str, ...]` and `FLOORED = frozenset({'repo_fix', 'browser_flow'})` copied from register.tsx, and `floor_word(prompt: str, family: str | None) -> str | None` (word-boundary match, `None` when the family is not floored).

- [ ] **Step 1: Failing tests** (`tools/test_classify.py`, each a `classify('general-purpose', prompt)` assertion):
  - "What is the cause of the failing build on CI? Fix it, then run npm test and report." -> `code-change`
  - "Fix the login bug: navigate to localhost:3000, click sign in, verify the dashboard loads." -> `code-change`
  - "Research the prefix cache behaviour and write up findings" -> `research-synthesis` (Review Focus 3)
  - "Find out which version of react we use in apps/web and upgrade it" -> `code-change` (not fact-lookup)
  - "Check the Node docs for the minimum supported version of fetch" -> `fact-lookup`; "Which release added streaming?" -> `fact-lookup`
  - "Write a unit test for parseDate" -> `code-change`
  - "Summarize the changelog in the browser and click through the docs" -> not `browser-flow` (`log in` must not match `changelog in`)
  - `floor_word('fix the payments migration', 'repo_fix') == 'payment'`; `floor_word('the author fixed it', 'repo_fix') is None`; `floor_word('drop table users', 'web_research') is None`
  - the existing by-type cases from `tools/test_status.py:37` copied here unchanged.
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run `python -m unittest tools.test_classify tools.test_status`; PASS (the parity test in test_status.py compares the lists against the widget and will fail until C2; note it, do not edit test_status.py).
- [ ] **Step 5:** Commit: "classifier: word boundaries, code before lookup and browser, the floor words in Python".

### Task C2: the widget classifier mirrors it, and names the class

**Files:**
- Modify: `register.tsx` lines 1375-1460 (lists, `matchFamily`, `FAMILY_CLASS`, `classOf`)
- Test: `mod/tests/classify.test.tsx`

**Interfaces:**
- Produces: `classifyCall(agent: string, prompt: string): { cls: string; family: string | null; why: string }` with `cls` the consumption.py class name and `family` the measured family or null (`code-change` has family `repo_fix` only when RUNNER matched, as today). `matchFamily(agent, prompt)` becomes `const m = classifyCall(agent, prompt); return m.family ? { family: m.family, why: m.why } : null` so lane A's call sites keep working. `classOf(agent, family)` is replaced by `classifyCall(agent, prompt).cls` inside `decideCall` (one-line change at the override lookup; lane A is told in task 9 if the line moved).
- The lists and order are those of C1; phrases matched with `new RegExp('\\b' + escaped + '\\b')`.

- [ ] **Step 1: Failing tests:** `classify.test.tsx` runs the C1 prompts through an Agent call in auto mode and asserts the spawn model: the CI-build prompt is not routed; "Research the prefix cache..." routes as `research_synthesis` once that family is decided in STATUS (else not routed and not `code-change` in the log); a project override on `code-change` applies to "fix the bug in parser.py" with no runner word (spawn model is the override's).
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run `claude plugin test mod` and `python tools/test_status.py` (the parity test now passes); PASS.
- [ ] **Step 5:** Commit: "widget: one classifier that names the class; overrides on code-change apply".

### Task C3: replay prices what the router would move

**Files:**
- Modify: `tools/replay.py` `replay`
- Test: `tools/test_classify.py`

**Interfaces:**
- Consumes: `consumption.floor_word`, `overrides.read()` (existing), `status.collect`'s `families[].last_check`.
- `replay(usage, routing, families=None, ovr=None)`: a call is moved only when `floor_word(c['prompt_text'], fam) is None`, the family's `last_check.verdict != 'REGRESSED'`, no override for `(c['project'], c['class'])` (an override moves it to the override's model instead), and `c.get('model_asked')` is absent or dearer by `status.tier_of`. `moved` compares `status.tier_of(c['model'])` with the decision's tier. Rows gain `'held': int` (floored or regressed) and the text prints it.

- [ ] **Step 1: Failing tests:** a usage dict with two `code-change` calls, one prompt "fix the payments migration, run pytest": `saved` counts one call and `held == 1`; a family with `last_check: {'verdict': 'REGRESSED'}`: `moved == 0`; a call with `model_asked: 'haiku'`: not moved.
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run; PASS. `python3 tools/replay.py` on this machine prints the `held` column.
- [ ] **Step 5:** Commit: "replay: the live router's gate (floor, REGRESSED, override, the asked model)".

---

## Lane D: the numbers the pane shows

### Task D1: the full timestamp on calls and changes

**Files:**
- Modify: `tools/consumption.py` `collect` (line 282 `'ts': ts[:16]`), `local_day`; `tools/changes.py` (`at` with seconds, `%Y-%m-%dT%H:%M:%SZ`)
- Test: `tools/test_numbers.py`

**Interfaces:**
- Calls carry `ts` in full (`2026-11-21T02:30:15.000Z`); every consumer that compares `ts` slices both sides to 16 (`status.py:775`, `consumption.py:265`) or compares full strings; `local_day` treats a naive string as UTC (`replace(tzinfo=utc)` when `tzinfo is None`).

- [ ] **Step 1: Failing tests:** `test_local_day_trimmed_is_utc`: with `TZ=America/New_York` (set via `time.tzset` in the test, skipped on Windows), `local_day('2026-11-21T02:30') == '2026-11-20'`; `test_slots_use_the_call_day`: a call at `2026-11-21T02:30:15.000Z` sits in the same slot as a daily bucket on 2026-11-20; `test_change_minute`: a change at `...T10:15:00Z`, a main row at `10:15:30Z` and a call at `10:15:10Z` are both after it.
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run `python -m unittest discover -s tools -p 'test_*.py' -t .`; PASS.
- [ ] **Step 5:** Commit: "calls keep their full timestamp; a trimmed one is UTC".

### Task D2: an effort change is measured by the per-message delta

**Files:**
- Modify: `tools/status.py` `realized_savings` (`main_same_work`), `verdicts`
- Test: `tools/test_numbers.py`

**Interfaces:**
- `main_same_work(after_seg, ref)` returns `None` when `ref[0]` equals the after segment's dominant model (`dominant(...)`), so the existing `per_msg_saved` fallback runs; the history row gains `'basis': 'same-work' | 'per-message'` and `text()` prints it.

- [ ] **Step 1: Failing tests:** a `mark effort low` event, Opus before and after, 100 messages each side, before per-message $0.12, after $0.09: `realized['saved'] == 3.0` and `basis == 'per-message'` (Review Focus 4); `verdicts` on it is not "wrong so far".
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run; PASS.
- [ ] **Step 5:** Commit: "an effort change on the same model is measured per message, not by same-work".

### Task D3: the lookup and explore arithmetic

**Files:**
- Modify: `tools/status.py` `suggest` (the `lookups` and `explore` suggestions), `tools/consumption.py` `collect` (calls with no matched agent)
- Test: `tools/test_numbers.py`

**Interfaces:**
- A call with `cost None` gets `'unmatched': True` and is excluded from `n` and `cost` in `by_class` (counted in `by_class[cls]['unmatched']`); `lookups` computes `stake` and `saving` on the non-Web-Researcher calls only.

- [ ] **Step 1: Failing tests:** `by_class['fact-lookup']` with 3 priced calls and 2 unmatched: `n == 3`, `unmatched == 2`; `lookups` with two general-purpose calls at $1 each and one Web Researcher call at $0.02: `stake == 2.0`, `saving == [2.0 - 2*0.022]*2` within a cent.
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run; PASS.
- [ ] **Step 5:** Commit: "suggestions: unmatched calls counted apart, the lookup saving on the calls it would move".

### Task D4: `escalation_rung` checks what it says it checks

**Files:**
- Modify: `tools/status.py` `escalation_rung` (~337-366)
- Test: `tools/test_numbers.py`

**Interfaces:**
- The `step_up` branch is kept only when the family's evidence has a cell for that model and effort with `n >= RUNG_MIN_N` and `rate >= default_rate - RUNG_MARGIN`; otherwise it falls through to the evidence rule. The evidence rule also requires `tier_of(candidate) > tier_of(default)`. The returned `model` is always a catalog id (`decide.model_id`; the alias form is left for task 9 if B2 has not merged).

- [ ] **Step 1: Failing tests:** a routing.json `step_up` of `sonnet low` whose evidence cell has `n: 12`: the rung is the evidence rule's answer, not the step_up; a family with default `sonnet` and a `haiku low` cell at `n: 40, rate: 1.0`: rung is `None`, not haiku.
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run; PASS; `python3 -c "import sys; sys.path.insert(0,'tools'); import status, json; r=json.load(open('routing.json')); print({f: status.escalation_rung(rf) for f, rf in r['families'].items()})"` gives the same rungs as today (find_feature, fix_bug, write_tests, repo_fix, web_research -> sonnet low; the rest None).
- [ ] **Step 5:** Commit: "escalation_rung: the step up needs its twenty trials, a rung is a stronger model".

---

## Lane E: the environment that defeats routing, the agents on disk, the docs

### Task E1: advice for the overriding environment

**Files:**
- Modify: `tools/status.py` `install_state` or the `advice` list in `collect`
- Test: `tools/test_env.py`

**Interfaces:**
- Produces: `env_advice(env: Mapping[str, str], settings: dict) -> list[str]`: one line each for `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` ("set: Claude Code ignores every agent file's model; the routing is dead until it is unset"), `CLAUDE_CODE_EFFORT_LEVEL` ("set: overrides the agent files' and the router's effort"), `CLAUDE_CODE_SUBAGENT_EFFORT` ("set: unmeasured subagents inherit it, not the session's effort"), and a `permissions.deny` entry matching `Agent(model:` in `~/.claude/settings.json` ("a permission rule on Agent(model:...) can deny a routed call"). Appended to `advice`.

- [ ] **Step 1: Failing tests:** each variable set alone yields exactly one line naming it; none set and no rule yields `[]`.
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run; PASS; `python3 tools/status.py --doctor` (or the doctor verb the file has) shows the lines when `CLAUDE_CODE_EFFORT_LEVEL=low` is exported.
- [ ] **Step 5:** Commit: "doctor: the environment variables and permission rule that defeat the routing".

### Task E2: `apply_agents.rewrite` survives a bad file

**Files:**
- Modify: `apply_agents.py` `rewrite`, `main`
- Test: `tools/test_env.py`

**Interfaces:**
- `rewrite` strips a BOM, raises `ValueError('no frontmatter')` or `ValueError('unterminated frontmatter')`; `main` catches `ValueError` and `UnicodeDecodeError` per file, prints `skipped <name>: <reason>` and continues; the exit code is 1 when any file was skipped.

- [ ] **Step 1: Failing tests:** a file starting with `﻿---` is rewritten with the keys; a file without a closing `---` is skipped and the next file is still written; `main` returns 1.
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run; PASS.
- [ ] **Step 5:** Commit: "apply_agents: a bad agent file is skipped and named, the rest are written".

### Task E3: what is on the machine, measured and written down

**Files:**
- Modify: `ROUTING.md` (the agents paragraph and line 97), `mod/README.md` (hard-line wording: "a call that would run unmeasured"; the three variables), `results/prefix/README.md`
- Test: none (a measurement and prose)

- [ ] **Step 1:** Run `python3 tools/fixed_text.py` (its documented invocation) twice: once as the folder is, once with the 37 frontmatter-less Markdown files moved to a temp folder and restored after. Record both token counts in `results/prefix/README.md` under "2026-11-26: non-agent Markdown in ~/.claude/agents".
- [ ] **Step 2:** If the difference is above 500 tokens, change `prune_agents.py`'s docstring rule and move them (`agents.unused/_docs/`) in the same commit; else write "no effect" and leave them.
- [ ] **Step 3:** ROUTING.md: the agents table says which files the repository ships and that the others are routed where present ("2 of 5 absent on the author's machine on 2026-11-26"); line 97's `product-manager.md` sentence is corrected (moved aside on 2026-11-01). Add the three variables and `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` to the precedence paragraph, with the docs URL.
- [ ] **Step 4:** `catalog/models.json`: check `cache_read_per_mtok` of `claude-fable-5` (1.0) and `claude-opus-5` (0.5) against https://www.anthropic.com/pricing (WebFetch); correct the wrong side of each pair, set `verified_date` to today. These rates scale every same-work and prefix figure.
- [ ] **Step 5:** One spawn on the installed CLI: `claude -p` with a prompt that makes the main model call `Agent` with `effort: low` on a `fable` agent, then read the transcript's request for the subagent's effort; record the result (honoured or not) in ROUTING.md next to the precedence rule, with the CLI version. In the same session, set `pressureHard: 1` with a mocked-full window and skip an unmeasured Agent call: record whether the main model received the `{ deny }` text as a denial or as a stringified object (spec section 2, first item). If either is not honoured, open an item in GAPS.md in task 9.
- [ ] **Step 6:** Commit: "docs: the agents on this machine, the overriding environment, the prefix of the non-agent files measured".

---

## Lane F: fixtures, CI and the small tools

### Task F1: recorded fixtures through `consumption.collect`

**Files:**
- Create: `tools/make_fixture.py`, `tools/fixtures/projects/<project-key>/<session>.jsonl` and `.../<session>/subagents/<agent>.jsonl` (a main session with two Agent calls, one subagent file, a resumed session; redacted)
- Test: `tools/test_fixtures.py`

**Interfaces:**
- Produces: `make_fixture.py <session.jsonl> <out-dir>` copies a transcript keeping only `type`, `timestamp`, `message.id`, `message.model`, `message.usage`, `message.content[].type/name/id/input.subagent_type/input.description`, `agentId`, `isSidechain`, replacing every other string with `x` of the same length; prompts are replaced by their class-bearing first sentence.
- Tests set `CLAUDE_CONFIG_DIR` to a temp copy of `tools/fixtures` before importing `consumption` (or reload it), then `collect(days=10000)`.

- [ ] **Step 1: Failing tests:** `collect` finds 2 Agent calls, each with `msgs >= 1` and `cost is not None`; the subagent's requests are counted on its call; the resumed session's rows are not counted twice (the dedup key).
- [ ] **Step 2:** Run; FAIL (no fixtures). **Step 3:** Write `make_fixture.py`, record the fixtures from this machine, check them by eye for anything not redacted. **Step 4:** Run; PASS.
- [ ] **Step 5:** Commit: "fixtures: recorded transcripts through the consumption scan".

### Task F2: dedup by message id, the last output wins

**Files:**
- Modify: `tools/consumption.py:232`, `tools/usage_scan.py:40` (the dedup key) — note: lane D owns `collect` from line 152; this task changes only the dedup expression, and task 9 resolves the hunk if D's edit touches the same lines
- Test: `tools/test_fixtures.py`

**Interfaces:**
- Dedup by `message.id` alone, keeping the row with the largest `output_tokens` (a streamed message's rows carry rising counts).

- [ ] **Step 1: Failing test:** three rows with one id and `output_tokens` 10, 50, 120: `output == 120`, `input` counted once (Review Focus 5).
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement. **Step 4:** Run; PASS.
- [ ] **Step 5:** Commit: "the consumption scan counts a streamed message once, at its last output".

### Task F3: the small tools

**Files:**
- Modify: `tools/usage_scan.py` (a `main()`, the `(no price)` label), `tools/upgrade.py:96` (`newer`), `tools/update.py:53`, `tools/test_status.py:738` (`redirect_stderr`)
- Test: `tools/test_fixtures.py`

- [ ] **Step 1: Failing tests:** `upgrade.newer('0.32.0-rc1', '0.32.0') is False` and `newer('0.33.0', '0.32.0') is True`; `update` picks the lexically newest `regress-*.md` from a shuffled list; `usage_scan` on a row with an unknown model yields a key ending in `(no price)`.
- [ ] **Step 2:** Run; FAIL. **Step 3:** Implement; wrap the test at `test_status.py:738` in `contextlib.redirect_stderr(io.StringIO())`. **Step 4:** Run the whole discover; PASS with no usage text on the console.
- [ ] **Step 5:** Commit: "small tools: rc versions, the newest regress file, the unpriced label, a quiet test".

---

## Task 9: Integration and release (serial, on `pass-2026-11-26`)

**Files:**
- Modify: `tools/replay.py:31`, `CHANGELOG.md`, `mod/.claude-plugin/plugin.json` (version), `GAPS.md`, `README.md`, `mod/README.md`

- [ ] **Step 1:** Merge in this order, running the full suite after each: B, C, D, F, E, A (`claude plugin test mod`; `python -m unittest discover -s tools -p 'test_*.py' -t .`; `python bench/common/test_harness.py`; `claude plugin validate mod`).
- [ ] **Step 2:** Resolve the known adjacencies: `replay.py:31` -> `decide.model_id(d['model'])`; `decideCall`'s override lookup uses `classifyCall(agent, prompt).cls` (C2) inside A1's `blockedBy`; D's and B's neighbouring hunks in `status.py`; F2's dedup line inside D's `collect`.
- [ ] **Step 3:** Run `python3 tools/status.py` and `python3 tools/replay.py` on this machine; compare the pane's spend and the monitor's cost for one subagent on `claude-opus-5-5` (they must agree to the cent).
- [ ] **Step 4:** `CHANGELOG.md` 0.33.0 entry (the gate, the prices, the classifier, the numbers, the environment advice, the fixtures), `plugin.json` version `0.33.0`, `python tools/release.py --check` passes. `GAPS.md`: a "From the 2026-11-26 review pass" paragraph pointing at `docs/reviews/2026-11-26-pass.md`, listing what stays open, by name: the stacked timers on a re-fired `session.start`, `saveReport`'s cwd, the re-issue similarity on sibling searches, the subagent's own prefix write (GAPS 10), `BENCH` substring skip keys, nested Agent calls inside subagent files, `decide.fmt_cand` on a cell without wall times, the `PREFIX_TOKENS`/`prefixShareOf` and `sh()` and date-format duplicates, the field items of section 8.8 (failure causes, a maximum tier and a delegation cap, a cooldown, the cold-send guard, the delegated-share line), and the effort or deny check if E3 found either not honoured. README and mod/README claims re-read against sections 1 and 4.
- [ ] **Step 5:** Commit: "widget 0.33.0: the 2026-11-26 review pass ..." in the repository's style; merge `pass-2026-11-26` into `master` (superpowers:finishing-a-development-branch); remove the worktrees.
