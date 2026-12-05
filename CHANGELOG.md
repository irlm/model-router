# Changelog

The widget's version is `mod/.claude-plugin/plugin.json`; the directory publishes a new version when it
rises. Earlier versions are the `widget x.y.z:` commits in the git log.

## 0.35.0 — 2026-12-05

- **What was reached stays in view.** The pane's "up to $N less" is what is still open, so it falls as the suggestions are applied
  and the 30-day window moves past the dear weeks; the per-change figure needs its change inside the window, and a change of
  2026-11-02 had left it. `tools/savings.py` keeps the other half in `~/.claude/model-router/savings.json`: each month of the
  person's own sessions (messages, cost, tokens by kind), and the same tokens, kind by kind, at the first month's price per
  token. Volume and the cache share cancel out; what is left is the price of a token, the model mix (fewer tokens for the same
  work are not counted: a floor). A month stays on record after Claude Code has deleted its transcripts. The suggestions' open
  total is recorded once a day and shown beside the most it has been. In the status text, the pane (the table in full, two lines
  otherwise), the status line (`$400 less since 2026-09`) and the monthly ledger. One scan of the transcripts a day.
- **A workflow script's agents are routed.** They have no Agent tool call, so the decision is made on `agent.spawn` (`e.workflow`):
  auto routes, shadow logs, ask leaves the agent as asked and logs it (a script starts dozens: no question per agent). The gate,
  the risk floor and a standing escalation hold as for an Agent call. The engine applies a hook's model and prompt to a workflow
  agent, nothing else (the engine's types, 2.1.337). GAPS item 15.
- A routed agent whose own turn ends in an error or a refusal escalates its family, whatever the Agent call's result said (a
  background agent, a workflow's agent). The report of `/router monitor save` is written under the session's folder, as the
  export of a saved run is. GAPS item 12.
- `decide.py`: every candidate shows its interval by task beside the one by run (repeats of a task are correlated), the table
  names the families where a wrong answer reads as right (`silent`: web_research, research_synthesis), `--unit task` decides by
  the task interval, and `--min-saving` (0.25) keeps a cheaper candidate from taking the default for a saving not worth the
  move. With the defaults the routing is what it was; `--unit task` would move web_research from haiku to sonnet (0.87 against
  0.83 over 26 tasks) and nothing else: not applied, the person's call. A cell with no wall times no longer raises. GAPS item 16.
- Removed: the monthly systemd timer (`tools/ledger.sh`, `tools/install_ledger_timer.sh`, the pane's `timer:` line, its advice).
  The widget writes the ledger itself since 0.31.0, and a unit installed before 0.34.0 called `ledger.sh --commit`, an argument
  the ledger no longer takes: it would have failed on the 1st. `systemctl --user disable --now model-router-ledger.timer`
  removes one. Also removed: the finished plan under `docs/superpowers/`.
- One command runner for `status.py` and `upgrade.py` (`claude_home.sh`); the prefix size reaches the widget from `status.py`
  (it was written in both); a benchmark session is told from the person's own by a name part, not a substring
  (`local.is_bench`: `my-scratchpads` is not `scratchpad`). GAPS items 12 and 13.
- The `{ deny }` a skipped call returns at the hard line is the engine's documented shape for `tool.call` (the model reads the
  text as an error result): GAPS item 11, settled from the types. The tests' spawn mocks carry the engine's current shape
  (`provider`, `background`, `fork`): 117 type warnings from `claude plugin validate` down to 25, none in the widget. GAPS item 20.

## 0.34.2 — 2026-12-05

- A command given while another job runs says which one: `Not started: usage ledger is still running (one job at a time; the pane
  shows it). Run the command again when it ends.` Until now the answer was `Not started.` with the reason in a toast only. Seen on
  an upgrade from 0.24.0: the new widget wrote its first ledger by itself right after `/reload-plugins`, and the `/router upgrade`
  typed next met it. A missing Python is said the same way.
- The refresh clock and the upgrade check are armed once per loaded module: a `session.start` fired again stacked a second clock
  (GAPS item 12). The check resolves the checkout first, so a machine with the install's clone only does not run it in the
  configured path that is not there.
- `dearer` leaves a call as asked when the decision names a model or an effort the widget does not rank (it compared against
  `undefined`, which gave the same answer by accident; the four type warnings of `claude plugin validate` in the widget are gone).
- The pane's advice and `/router doctor` name another `PreToolUse` hook in `settings.json` whose matcher names Agent or Task (a
  second router, a gate that demands a model): both see each call and which one's model wins is not documented. A catch-all
  matcher is not counted. From the field (tzachbon/claude-model-router-hook says so of its own hook).
- The READMEs say how an install older than 0.30.0 is upgraded (it has no `/router upgrade` and no "newer version" line): the two
  `claude plugin` commands, or `python3 tools/upgrade.py` from a checkout; any version goes straight to the newest.

## 0.34.1 — 2026-12-01

- The default branch is `main` (renamed from `master` on GitHub). An install's clone, or a checkout of your own, still on `master`
  cannot pull once the remote branch is gone, and Claude Code's `marketplace update` pulls the clone's branch by name: `/router
  upgrade` now renames a local branch whose remote branch disappeared to the remote's new default and tracks it, before any pull
  (`tools/upgrade.py heal_branch`, tested on a real repository pair). The pane's advice says when a branch tracks a remote branch
  that is gone (`git fetch --prune` in the status read). `master` stays on GitHub as a mirror of `main` while the installed
  machines upgrade; it is deleted once every pane shows 0.34.1 or later.

## 0.34.0 — 2026-11-26

The usage ledger leaves the repository. The repository is public, and the monthly entry was committed and pushed from each
machine (`tools/ledger.py --commit`, the pane's Ledger now, the Linux timer): a usage entry can carry what a machine did, and one
more column later it would have carried a name. Now:

- `tools/ledger.py` writes `~/.claude/model-router/ledger/usage-<date>.md` (CLAUDE_CONFIG_DIR moves it), beside the change log and
  the routed log; `--commit` is gone, the timer unit and the pane call it without arguments, and `ledger/usage-*` is git-ignored.
  The three entries committed in November are removed from the tree (they hold counts, model names and dates; history keeps them).
- `status.py` reads the ledger date from there, so every machine starts with none: the widget writes the first entry itself, on
  any checkout (the marketplace clone included), then one a month, once a day at most. Nothing it writes is shared.
- No aggregate across machines: each one reads its own. Asked and decided on 2026-11-26.

## 0.33.1 — 2026-11-26

The whole-branch review of 0.33.0, its two findings fixed:

- The CODEREF phrase `in apps/` ended in a slash, which the whole-phrase boundary then refused: "what is the latest version of the
  router in apps/web" was a web lookup to haiku, the one case the phrase was added for. The phrase is `in apps`, in both lists.
- `tools/replay.py` left a call alone when it asked for the decided tier or a cheaper one, override or not; the live router sends a
  call to its project override up as well as down, so the replay priced an override that costs more as free. An override decides
  the target first; a negative saving shows what it costs.

## 0.33.0 — 2026-11-26

The 2026-11-26 review pass (`docs/reviews/2026-11-26-pass.md`: four readers over the widget, the Python data side, the subagents
against the current docs, and the field since 2026-11-18), its confirmed defects closed:

- **One gate for every path that moves a call.** `blockedBy` checks the project override, the REGRESSED suspension and the risk
  floor, in that order; `decideCall`, the escalation step up, the hard line, shadow mode and main-session effort all ask it. The
  step up ran before those checks: while a family stood escalated, a "payments migration" fix went to sonnet without a question,
  a regressed family was routed and an override ignored. The hard line asks about every call that would run unmeasured (a family
  nothing has decided, a regressed one), not about calls with no family word, and leaves an agent file that pins haiku alone;
  the window is re-read before the decision and the pressure flag drops when the windows cannot be read (a stale 96% kept
  forcing auto). Shadow mode shows what the gate would hold (`as asked (floor)`, `as asked (regressed)`). One test pins the order.
- **Prices once, by exact id.** `tools/status.py catalog_prices` puts the catalog's rates under `catalog.prices` in the status JSON
  and the widget prices tokens from it by exact model id, then by the longest id a dated variant extends, then by the family
  table marked inexact. The widget's own table priced claude-opus-5 and claude-opus-4-8 at Opus 5.5's rate and claude-haiku-4-5
  at a tenth of its rate, and kept the cache-read rates twice. Every Anthropic rate re-verified on the platform pricing page
  (2026-11-26). The tier suggestion priced Fable 5.2 spend with the ratio measured on Fable 5.1 (60-63% where the list prices
  allow 50-54%): the tokens' own ratio against each Fable id now, said per id. `decide.model_id` is the one alias resolver.
- **One classifier, whole phrases, code first.** The lists mirror between `register.tsx` and `tools/consumption.py` as before,
  but a phrase matches whole with its plain inflections ('fix' is not in 'prefix', 'log in' not in 'changelog in', 'auth' not in
  'author'), and a code word anywhere makes the call a code change before the lookup and browser rules see it ("what is the
  cause of the failing build, fix it" and "fix the login bug: navigate, click sign in" no longer go to haiku). `classifyCall`
  names the ledger's class for every call, so an override on `code-change` applies to a fix with no runner word (it was `other`
  to the router). New phrases for lookups, single tests and local questions; `floor_word` and the RISK list in Python.
- **Replay through the gate.** `tools/replay.py` holds a floored ask and a regressed family at what they cost (`held`), honours a
  project override, leaves a call that asked for the decided tier alone, and compares tiers for `moved`.
- **The numbers.** Calls keep their full timestamp (a trimmed one read as local time put evening calls on the next day's slot
  west of Greenwich; `ts_key` orders a change log's minute against a transcript's second; changes are recorded to the second).
  An effort change on the same model is measured per message, not by same-work, which read 0 by construction and called every
  effort change "wrong so far". Unmatched Agent calls count apart from the priced ones; the lookup saving prices the calls it
  would move. `escalation_rung` keeps routing.json's step up only with its twenty trials at the rate and requires a stronger
  tier; the rung carries the alias (`model`) and the catalog id (`model_id`). The pane's routed count is the status line's (an
  escalation is not a routing); the advise estimate uses the output it has; `/router routing banana` says the modes.
- **The scan.** A streamed message whose rows carry rising counts is counted once, at its last output (`usage_delta`). A recorded
  session (`tools/fixtures/projects`, every text replaced by `tools/make_fixture.py`) runs through `consumption.collect` in the
  tests. `usage_scan.py` is a function with the `(no price)` label.
- **The environment that defeats routing.** To check names `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`, `CLAUDE_CODE_EFFORT_LEVEL`,
  `CLAUDE_CODE_SUBAGENT_EFFORT` and a `permissions.deny` rule on `Agent(model:...)` when set. Checked on the installed CLI: a
  per-invocation `effort: low` is honoured by the subagent's requests. `apply_agents.py` skips and names a file that is not an
  agent file instead of dying mid-loop. The 37 non-agent Markdown files in `~/.claude/agents` measured at zero prefix cost.
- **Tests.** The widget's helpers in `mod/tests/helpers.tsx` and a test file per lane (61 tests across 4 files); the tools'
  tests discovered by pattern (101; the Replay class had sat below `unittest.main()` since 0.32.0 and never ran).

## 0.32.0 — 2026-11-20

The five gaps the 2026-11-18 pass had left open, closed:

- **The step up for every family that has one measured.** `tools/status.py escalation_rung` reads it from the evidence: the
  cheapest other Claude model at the default's rate or above (less the decision margin) with twenty trials or more, on the same
  variant; routing.json's `step_up` first when it has one. find_feature keeps sonnet low (144/144); web_research gets sonnet low
  (26/26, $0.062), repo_fix sonnet low +vitest (24/24), fix_bug and write_tests sonnet +kunit (42/42, 20/20). browser_flow (sonnet
  37/42, under the rate) and research_synthesis (opus 12/12, under twenty trials) have none and go to "as asked". The Wilson bar
  was not the rule for a rung: it refused a 26/26 cell against a 76/78 one for its n alone, and a rung is for the task the
  default just failed, so a candidate at the same measured rate on another model is what is wanted.
- **The prefix share and the delegation break-even.** A spawn re-reads the 23k prefix from the session's cache on each request
  before it does anything (cents; never more than its own cache-read tokens). The Routing frame says "prefix 88% of its cost" per
  ended agent above 60% and counts them at the foot; the
  suggestions carry the same per class from the transcripts (`prefix:<class>`, learned, the prefix part as the upper bound of
  what inline would have saved), with the per-agent request count now kept by the consumption scan.
- **Shadow mode and replay.** `/router routing shadow` logs what auto would have done (`shadow` in the log, "1 would have been
  routed (shadow)" in the pane) and moves nothing. `tools/replay.py [candidate.json]` and `/router replay [candidate.json]` price
  the last 30 days under the current routing or a candidate file: every call of a covered class at the rates of the model the
  routing decides for its family, per class and in total, the same-work figure the realized savings use.
- **The hard pressure line.** From `pressureHard` (95%, /config) an Agent call that no measured family covers is asked about
  before it runs on the session model: run it, or skip it, in which case the main model is told the router skipped it and to go
  on with what it has (`skipped` in the log); auto mode says so once per episode. Nothing unmeasured is moved down at any pressure.
- **The command names.** The regression check is `/router recheck` (`update` still works and says so); `upgrade` updates the
  install; `replay` is new. The advice lines and the pane's button name `recheck`.

## 0.31.0 — 2026-11-18

The gaps the 2026-11-18 review pass left open, implemented where they pay: the router moves calls up as well as down,
and the pane notices what it used to miss.

- **Up as well as down.** An escalated family goes to its measured step up first (`step_up` in routing.json; find_feature:
  sonnet low, 144/144, a tenth of the session model), to "as asked" when the step up fails or is re-issued too; the
  escalation jumped straight to the session model at 30x. A family whose last regression check said REGRESSED on this
  Claude Code version is not routed until a check passes. A fix or a browser flow whose ask names auth, passwords,
  credentials, payments, billing, a migration, production, a deploy or a destructive command is held by the risk floor:
  as asked, no question, `floor` in the log. Main-session effort goes back up when the turn makes an Agent call (it
  orchestrates), not only after three tool errors.
- **What a routed agent must have done.** A routed fix (measured with the runner in the loop, 72/72) that ends without a
  test command of its own is marked `!` "finished without running the tests" and its family escalates as after a failure;
  a routed code search that answers "not found" is marked, not escalated. The subagent's own Bash calls are watched for
  a runner command.
- **Window pressure and the burn rate.** The Limits frame and the status line say when a window would run out at this pace
  (`5h 62% (out ~15:40)`), from the readings the session took (each refresh, each turn's end). From the pressure line
  (`pressure` in /config, 80%, 0 off) routing goes auto without asking and main-session effort goes auto for the rest of
  the window, back to your modes when it comes under; escalations still win. `/router check` carries the Limits lines.
- **A model with no receipts has an alarm.** The transcripts have run on claude-fable-5-2 and claude-opus-5; the ratios
  were keyed on 5-1 and 5-5 ids, so the 5.2 spend dropped out of the tier suggestion and nothing said the ratios were
  another model's. Ratios are keyed by tier now; To check names each model in the window that no family's evidence
  covers, with what routing.json plans to run for it.
- **Your own Opus against your own Fable.** The tier suggestion shows the two tiers' rows side by side (cost per message,
  output apart) once the window has fifty messages on each: the A/B that already ran here, a hint beside the benchmark's
  ratio. The `other` bucket, when it is the largest subagent spend, gets its own unmeasured line with what the calls were.
- **The check's floor and the unchecked families.** Each last regression verdict carries what the sample could have caught
  (`ok 6/6 (fails at <=3/6)`); a decided family that can run here and has no check on this version is advice; `/router
  check` lists the families not checkable on this machine.
- **The ledger writes itself on any OS.** A checkout of your own whose last ledger is a month old gets one at the next
  refresh, once a day (what the Linux systemd timer did); GAPS item 6 closed.
- A short question about the code in front of the model ("what is the cause of this crash in parser.c?") is no longer a
  fact lookup for the Web Researcher, in the router and the ledger alike.
- Day buckets and weekly slots are local days ending today, the oldest clipped to the window (the first day of the window
  was in the total and in no slot; evening work west of Greenwich landed on the next bar). `decide.py`: a task every run
  lost to the harness no longer records `pass_k 0.0`, a family whose default is missing from the catalog no longer
  crashes the dry run, and a candidate without wall time no longer sorts as the fastest. `tools/runs.py import` compares
  calls by identity, not by dict equality over 2000-character prompts. The bench refuses to `git reset --hard` anything
  that is not a linked worktree, and an overlong `claude` run is a timeout receipt, as for codex.

## 0.30.1 — 2026-11-18

A review pass with three readers (the code, the features, the field: twenty-odd Claude Code routers and monitors of
2026) found nine defects in what the pane shows and what the router moves; all fixed here, each with a test. `GAPS.md`
has what the pass left open.

- The pane showed the wrong evidence for `fix_bug` and `write_tests`: `variant_of` looked for `kunit` in routing.json's
  "(KUnit)", found nothing, and read the cell without the runner (16/21, 5/10) instead of the decided one (63/63,
  30/30). Lower-cased; `evidence_of` is one function, and a test checks every decided family finds its cell.
- The router routed upward too: any call whose model and effort differed from the decision was moved, so a research
  note asked at haiku went to sonnet, and an Explore already on haiku with no effort said was toasted and counted as
  routed. Only a call that asks for something dearer is routed now (a bigger tier, or the decided model above its
  effort); `inherit` is the session's model.
- Every "saved $X since <change>" was biased toward "cost up": the counterfactual priced cache writes at the 5-minute
  rate while the actual side used the receipt's split (all 1-hour here), so the same work on the same model read as a
  loss of a third of its writes. The split now travels with the tokens (`cache_write_5m/1h`) and one function
  (`catalog/price.py cache_write_split`) prices every write; the idle-return and re-write costs were understated 1.6x
  the same way.
- The status line's "up to $N less" summed overlapping suggestions: effort, tier, the prefix and a project's re-reading
  each price the same main-session messages, and the line read "up to $557 less" on $557 spent. The upper bound is
  now the Agent-call suggestions summed plus the largest main-session one, and the pane says so under the header.
- A routing change was credited with the main sessions' delta: "saved $1.28" for `routing: auto` was $1.19 of main
  sessions getting cheaper by themselves. A change to the Agent calls (routing, apply, override) scores its classes
  only; its main-session line is shown and marked not scored; a `mark` still counts everything.
- The status line's `routed N` counted kept answers and escalations (three "Keep" answers read `routed 3`); it counts
  what was moved.
- An escalation after a failed routed call was stamped with the call's start, so a call that failed after 31 minutes
  wrote one already expired; it is stamped when the call failed. Expired escalations stayed on the pane for the
  session; they leave it when they are over.
- The ledger and the router classified differently: the ledger checked the agent type (`browser`, `review`) before the
  words and the browser words before the orchestrator rule, the router neither, so a "Code Reviewer" with a lookup in
  its prompt was routed to haiku and counted as a review. One order in both (the type, the orchestrator rule, the
  words), and a fixture of cases runs through both.
- The first 70 characters of every Bash line and 2000 of every answer went into the saved runs and, with `monitor save`,
  into the project's `docs/runs/`, secrets included. A value after a key-like name, a bearer token and the common key
  shapes are redacted before the widget keeps them.
- Docs: escalation lasts half an hour (the READMEs said the session); Python 3.9 (the README said 3.10); the "checkout
  has another version" line names `/router upgrade` (a GitHub install reads the plugin cache, `/reload-plugins` alone
  did nothing).

## 0.30.0 — 2026-11-18

- `/router upgrade`: the install brought up to date by the router itself, on any machine, with nothing but git and
  the `claude` CLI (`tools/upgrade.py`): the marketplace first (the GitHub clone, pulled again when Claude Code's
  own update leaves it stale, as it did on 2026-11-09; a checkout of your own fast-forwarded when clean and behind,
  left alone with uncommitted work), then the plugin's cached copy, then what remains in words: `/reload-plugins`
  in the open sessions. Until now only the workbench's `dotup` chained these steps, so a machine without the
  workbench had three commands to remember; the router does not depend on it any more, and `dotup` keeps running
  the same steps among its own.
- The pane says when GitHub has a newer version: `tools/upgrade.py --check` compares the newest `v*` tag with the
  install record, the widget runs it once a session, the answer is kept a day, and the advice line names the command.

## 0.29.4 — 2026-11-17

- The regression check's "web_research REGRESSED 0/6" of today was the grader, not the family: with no `--only`, four
  graders built the glob `runs-**.jsonl`, which Python 3.9's pathlib refuses, so nothing was judged and the silence
  counted as zero successes. The pattern is `runs-*.jsonl` without `--only`, and `regress.py` now says "grader failed
  (exit N): nothing judged" instead of REGRESSED when a grader exits non-zero. Re-graded, the six lookups were all
  correct with their pages.
- Claude Fable 5.2 in the catalog ($8 / $40 per million, $0.20 cache read, $10 / $16 cache writes, from Anthropic's
  pricing page, 2026-11-17) and in the widget's live price table; the transcripts have run on it since 2026-11-10, and
  the 30-day totals were understating it.

## 0.29.3 — 2026-11-17

- A sibling is not a re-issue. Two searches launched in parallel with similar words read as "a routed call re-issued
  within ten minutes", and the second was escalated to Opus (30x the routed cost) on a false premise. While a routed
  agent of that type with similar words still runs, a new call is a sibling and is routed like it; a re-issue is the
  same call again after the routed one has ended.
- An escalation lasts half an hour, not the session: it says a family is struggling now, and a wrong one (the sibling above)
  sent every later search of the session to Opus. `/router routing ask|auto|off` also clears the escalated families.
- A re-issue is the same call again in the same run (prompt or task). A similar search under a new prompt read as a
  re-issue of the last run's and was escalated, every run of the day phrasing its searches alike; the routed rows carry
  their run now and only a row of the current run counts.
- A parallel pair is two siblings. The engine issues a batch of Agent calls before any of them spawns, so the second of
  two similar searches saw the first's routed row and no running sibling, and was escalated. A routed call still pending
  its spawn counts as a sibling, and a re-issue needs half a minute to have passed (an answer takes time to fail).
- The staircase takes over whenever the grid would run past the pane's edge, not at a fixed depth: three agent levels in a
  100-column pane were drawn as the grid with the third level off-screen. The grid stays for what fits.

## 0.29.2 — 2026-11-17

- The panes redraw after a `/reload-plugins`. The second ticker that redraws the monitor while agents run was started in
  `session.start`, which a reload does not run again, so a reloaded widget drew the graph only when a prompt or a key
  wrote state: a run of eight agents on four levels went by with a frozen pane. The ticker now arms itself from any
  hook (a spawn, a turn, a render), and the main pane reads it too, so its agent rows and the session's elapsed move.

## 0.29.1 — 2026-11-17

- An orchestrator is never routed. A general-purpose agent told to "use the Agent tool to launch a Web Researcher: what
  is the default value of …" matched the lookup words and was routed to Haiku low, where it had no Agent tool and did
  the lookups itself: a flat run where a tree was asked for. A prompt that names the Agent tool, subagents, or launching
  in parallel is an orchestrator, whatever it delegates; the ledger counts it the same way, and the list test covers it.
- A spawn finds its own Agent call's decision by the call's id. It matched by the call's words within ten minutes, so a
  call repeated with the same words took the earlier call's decision (two orchestrators run as asked read as "routed" in
  the Routing frame). Rows without an id (older sessions) still match by words, within a minute.

## 0.29.0 — 2026-11-17

- The staircase takes four columns a level, not 23: the arrow and its context label sit on their own row on the trunk,
  the child box starts four columns right of its spawner, and the trunk (┃) runs beside every box of a branch that still
  has a sibling to come, so ten levels fit where two did. The pane, the text view and the report draw the same thing.
- The timeline, a view of its own (`t` in the monitor, `/router monitor timeline`, `## Timeline` in the report): the day
  as one bar per run with a lens on the run shown, then that run at its own scale, one row per agent in start order,
  indented by depth, the bar in the state's colour with a live edge, its tool calls as ticks and an error as ✗, elapsed
  and cost after it; a run of twenty rows or more folds its finished branches into one row each (`x` unfolds); `z`
  zooms the run lane out to the whole day. Nothing new is recorded: it is drawn from what the live state and the
  saved runs already hold.
- One box per agent. A resume (the engine re-invoking the parent when a child hands back, or a follow-up) is the same
  agent continuing, so its runs fold into one box: the runs counted (`· 3 runs`), steps, cost and tool calls summed, the
  time from the first start to the last end, the latest state. A chain of three agents drew as seven boxes with arrows
  carrying the hand-back's context; it is three. The events keep every resume; the saved run keeps every record; the
  Routing frame and the timeline have one row per agent too.
- A resumed agent keeps its spawner. When a child hands back, the engine resumes the parent without a parent id, and
  the resumed run's box hung under the session instead of under the agent that spawned it (seen in the first real
  four-level run: session → general-purpose → general-purpose → Explore, with the resumes of the middle two).
- `tools/prune_skills.py`, after a forked `/code-review high` of it (launched from inside a subagent, the first fork
  under an agent the monitor drew): its tests sat below `unittest.main()` and never ran (moved; 46 tests now); the
  revert record is written before `settings.json`, so a failed settings write cannot leave overrides nobody can undo;
  `--keep` restores a name pruned earlier instead of saying "keep" and leaving it name-only; a plugin skill is one whose
  prefix names an installed plugin, so a folder-scoped skill (`apps/web:deploy`) is the person's own; a settings file
  that is not a map is refused in one line; the file keeps its non-ASCII characters; the token figure counts the
  descriptions only (the names stay in the list); the "no listing yet" gate works on a summary without a skill listing.

## 0.28.0 — 2026-11-17

- The boxes stay for deep hierarchies. A run of four levels or more is drawn as a staircase of boxes (each child one
  step to the right of its spawner, under it, the arrow weighted as in the grid; about 13 columns per level, the boxes
  narrowed to fit) instead of the outline: the text view's drawing, now in the pane too. `o` cycles the outline, the
  grid however wide, and the automatic choice; `/router monitor outline` still prints the outline.

## 0.27.1 — 2026-11-17

- The buttons are back at the bottom of both panes, as before 0.27.0; what the top gets is one way up: the monitor's
  header line starts with `↑ Model router (m)`, so going back up never needs the bottom row, and the main pane, the
  root, has nothing above its sections. Refresh, Fetch origin and Pull stay verbs.

## 0.27.0 — 2026-11-17

- The buttons sit at the top of both panes, under the header, instead of below everything (a full pane meant scrolling
  to reach them). Refresh, Fetch origin and Pull are gone from the row: the status refreshes after every job and every
  30 minutes, and `dotup` pulls; `/router check`, `/router fetch` and `/router pull` still do them on demand.

## 0.26.2 — 2026-11-17

- 0.26.1's fix was wrong: `$.ui.place` places a pane as a row in the conversation, not in front. The rule in the engine
  is that a pane opened while another holds the focus (a button selected in it) stays behind, and opening an open pane
  changes nothing. The widget now keeps one pane at a time: opening the monitor closes the main pane and the other way
  round, so `g` and `m` swap them whatever holds the focus.

## 0.26.1 — 2026-11-17

- The Monitor button (`g`) did nothing after `m` had brought the main pane to the front, and the other way round: the
  engine keeps both panes open and shows one, and opening an open pane leaves the shown one as it is. (Fix replaced in
  0.26.2.)

## 0.26.0 — 2026-11-17

- The monitor draws a deep run as an outline: one line per agent, two spaces of indent per level, with the state,
  model and effort, elapsed, steps, cost and task, under the session's own line. The boxes stay for runs up to three
  levels under the session; from four levels (each level of boxes is 62 columns) the pane switches to the outline by
  itself and says so; `o` asks for the outline outright, or for the boxes however wide; `/router monitor outline`
  prints it. Depth comes from forks that spawn agents, workflows and teams; a plain Agent call's subagent has no Agent
  tool, so most runs are two levels.
- Forks, after a review of 0.25.0 by a forked `/code-review` (the first run the widget tracked as one): a fork is
  pending from the Skill call, not from its answer, since the fork's first request can arrive first; the answer's wording
  confirms it (both forms the engine uses) or drops it; stale entries are swept; a fork launched from inside an agent
  hangs under that agent; an unnamed skill is `fork /skill`, not `fork /`; one state read instead of three.

## 0.25.0 — 2026-11-17

- A forked skill shows in the monitor. `/code-review` and the other skills that run "as a fork of the session" never go
  through the Agent tool, so no `agent.spawn` reaches the widget and the run looked empty while they worked. The Skill
  tool's own answer ("launched (forked execution, running in the background)") now marks a fork as pending, and the
  first request under an agent id nothing announced, within minutes, is admitted as `fork /<skill>`: a box in the
  graph, its live tail, its end with cost, an event line, and a Routing line saying why the router left it alone (a
  fork runs on the session's model; there is no Agent call to route). A request under an unknown id with no fork
  pending is not invented. The agent admission the spawn hook did inline is one function now (`admit`).
- `prune_skills.py --agents` prints its section headers before the child's output, not after.

## 0.24.0 — 2026-11-10

- `/router prune skills`: the skills nothing on this machine loaded in the window are listed name-only (Claude Code's
  `skillOverrides` in `~/.claude/settings.json`: the name stays, `/name` works, the description leaves every request —
  here 42 skills, about 4k tokens a request). A dry run lists them; `move` writes it; `revert` removes exactly what
  was written (`<config>/model-router/skills-pruned.json` keeps the record), and a skill you overrode by hand is never
  touched. A plugin's skills are left alone, since they leave the list only with their plugin. `/router prune all
  [move|revert]` does the agents and the skills in one (`tools/prune_skills.py --agents`). The skills suggestion in the
  pane names this first. `tools/fixed_text.py` reports every unused entry, not only the eight largest.

## 0.23.0 — 2026-11-10

- The monitor has a `[ Routing ]` frame, between the graph and the events: one line per agent of the run with what
  the Agent call asked for → what it ran on (`inherit → haiku low`), the family, the decision (auto, routed, kept,
  escalated) and its evidence (`measured 214/216, $0.0046/success`; "family not decided yet"; "no measured family
  covers it"); the main session's effort gear within the run (down to the measured effort, back up after tool
  errors); and, once every agent has ended, the run's cost on the decisions against the as-asked figure — the same
  tokens re-priced at catalog prices and labelled `est`, since the as-asked run never happened. The text view and
  the saved report (`## Routing`) carry the same lines. A long run shows the five lines that moved the most
  (escalations first, then by what the routing changed) with "N more"; `r` in the pane, or `/router monitor top` against
  `/router monitor`, switches between the five and every line. While agents still run the cost line says "so far". An
  agent now keeps what its call asked for, the decision and its tokens (state shape `live-9`).
- Tests: the paths the engine hands back on Windows (`D:\home\me\…`) are compared in POSIX form, which is what made the
  widget's first CI run on the Windows runner fail (two tests).

## 0.22.0 — 2026-11-09

An audit of the repository, fixed in one pass:

- The classifier is one rule in two places, kept identical by a test: the widget's `matchFamily` and the ledger's
  `classify` now check in the same order (browser, lookup, research, fix) and a prompt that asks for a code change
  (`fix`, `bug`, `implement`, …) is never a research note, in both; the ledger no longer counts a `Plan` agent as
  code-explore work, since the widget does not route it (what is counted and what is acted on agree again).
- Every tool resolves `<CLAUDE_CONFIG_DIR or ~/.claude>` through `tools/claude_home.py`; `tools/usage_scan.py`,
  which the ledger runs, read `~/.claude/projects` whatever `CLAUDE_CONFIG_DIR` said.
- Transcripts last written before the window began are skipped unread (the 30-day figures cannot be in them), so a
  years-old `~/.claude/projects` is not parsed on every refresh; the files that are read are closed (the
  ResourceWarning in the tests, and a handle that blocks a move or delete on Windows).
- What could not be read is said: Details lists `not read: rate limits (…)`, `context size`, `marketplace file`,
  `saved runs` with the reason, instead of a pane that shows no limits and looks healthy.
- The second tick also runs while the main session's own turn runs, so its elapsed time and cursor in the monitor
  move between tool calls. A Python that failed is probed again at the next refresh instead of being kept for the
  session. `known_marketplaces.json` with a byte-order mark parses. A report asked before `session.start` named
  the folder no longer targets `/docs/runs`. The command's argument hint lists every verb.
- Tests: the overrides and the routed log under a Windows working directory (`C:\Users\me\proj` → `C--Users-me-proj`);
  the keyword lists of the widget and the ledger compared; the widget's tests run on Windows and macOS in CI, not
  only Ubuntu. `GAPS.md` rewritten as the list of what is still open; what the 2026-10-31 plan asked for and has been
  done is summarised under it.

## 0.21.2 — 2026-11-09

- The main session's panel in the monitor shows whenever fewer than two agents are *at work*. 0.21.0 counted the
  finished agents that keep their tail, so after a run of two or more agents the panel stayed hidden until the next
  run began; the session's own tool calls were going unseen between runs.

## 0.21.1 — 2026-11-09

- A prompt that runs a test command is not a research note. "Run pytest and report the failures" on a general-purpose
  agent matched `report` and was routed to the research family (Sonnet low) in a real session; the classifier now
  skips the research match when the prompt names a test runner, and the keyword is `a report` / `the report` /
  `report on`, not the bare word. The same change in `tools/consumption.py`, so the ledger counts it the same way.

## 0.21.0 — 2026-11-09

- The run monitor draws the main session before any agent runs, instead of one line saying nothing has run: the
  `00 main session` box carries its state (`● WORKING` while a turn runs, `● IDLE` after) with the turns and cost so
  far, and the main session has a live panel of its own (its last tool calls, an error in red, how long the turn
  has run or idle since when), shown whenever fewer than two agents are at work. Agents hang under the box as they
  spawn, as before. A Windows session with the monitor open and no subagent yet looked dead; it was waiting.

## 0.20.1 — 2026-11-08

- The glance keeps only what is acted on: the header bar with three dim facts under it (the repository, the
  30-day spend, the routed count), Session live, Agents, Limits, To check, and the top three suggestions with a
  count of the rest. Details (d) shows every section, as before; `/router check` prints them all.

## 0.20.0 — 2026-11-08

- The main pane drawn like the run monitor: a header bar (the session's turns, cost, cache hit, context and model
  on the right; the loaded version under it), then every section in its own frame with a title, the border in the
  section's colour (Session live cyan, Agents green while any runs, Limits green/yellow/red by the fullest
  window, To check yellow, Routed cyan), the job's output in a frame of its own (cyan while it runs, red when it
  failed), and the buttons in a footer with a new `g` that opens the monitor. The lines inside are exactly what
  `/router check` prints: the producers are shared, only the framing changed.

## 0.19.2 — 2026-11-08

- Tests only: 0.19.1 shipped with one expectation in the wrong order (rebuilt runs come back by start time), so its
  CI run is red; nothing in the widget or the tools changed.

## 0.19.1 — 2026-11-08

- Runs rebuilt from the transcripts: a call made inside a subagent's own transcript now joins the run of the
  call that spawned it, under it, as the live graph draws it, instead of standing as a one-agent run of its own
  (`/router runs import --rebuild` redoes the imported files). Every run time is local, the same clock the run
  folders are named by: the list, the history and the reports said UTC while the folders said local.

## 0.19.0 — 2026-11-08

- Runs. The agents a prompt spawns are one run (a resume or a nested spawn joins its parent's run); a named task
  (`/router task start <name>` … `/router task end`) groups everything under it across prompts. The monitor
  shows the current run alone, names it under the header (its place among the session's runs, its words, agents,
  cost, ended or running, saved), and `h` lists the session's runs to pick one, with `c` back to the current.
- Runs are saved: when a run's last agent ends (or the task is ended) its JSON goes to
  `<config>/model-router/runs/<day>/<time>-<words>.json` with every agent, its answer and the events; `/router
  runs` lists what is saved, `/router runs show <id>` prints one, `/router runs import [--days N]` rebuilds runs
  for the days before the widget watched from the transcripts' Agent calls (prompts, models, costs; no timing).
- Reports: `/router monitor save [id]` (or `s` in the pane) writes the run into the project as
  `docs/runs/<day>-<words>.md`: what was asked, the graph as text, the agents with model, effort, cost and
  outcome, their answers, the events. New `tools/runs.py` behind the list, show, export and import.

## 0.18.1 — 2026-11-08

- An agent stopped before it answered (aborted by the person or the session) was drawn as DONE; it is now
  STOPPED, in red like a failure, counted apart in the header ("1 failed, 1 stopped"), with its own event line.

## 0.18.0 — 2026-11-08

- The run monitor is drawn: a header bar, the graph as real boxes with a border in the state's colour (cyan
  for the main session, green at work, yellow quiet, red failed, dim when done) placed on a grid, a column
  per depth and a centred tree down the rows, the arrows between them in box-drawing glyphs weighted by the
  context sent with the token label on the branch; beside it, when the pane is 130 columns or wider, the live
  panels of the agents at work (their last tool calls, a blinking cursor), under it when narrower; the event
  log in its own frame; a footer with `g` (the same run as text lines, the earlier view) and `m` (the main
  pane). `/router monitor` still prints the text drawing. Not drawn, by design: a blocked state or dependency
  arrows, since the engine reports who spawned whom, not who waits on whom.

## 0.17.0 — 2026-11-08

- The run monitor, after a first real run: an agent the engine resumes under the same id (a hand-back, a
  follow-up) is a new run of the same box ("03 general-purpose · run 2"), not a new agent, and a child hangs
  under the run that was active when it spawned, so it is drawn once; the whole box carries its state's
  colour (green at work, yellow quiet, red failed); wider boxes so the cost is not cut; the top border as wide
  as the rest; when fewer than two agents run, the last finished keep their tail in the live section.

## 0.16.2 — 2026-11-08

- Python 3.10's argparse drops the `--` that 0.16.1 put before the overrides script's words, so `/router prefer`
  still failed there; the script now splits the words after `--` off itself before parsing.

## 0.16.1 — 2026-11-08

- The routed log was never written and `/router prefer` could not set an override: the project key is the cwd
  with its slashes as dashes, so it begins with a dash, and argparse took it for an option ("expected one
  argument"). The key now travels as `--project=KEY` to the routed log and after `--` to the overrides script.
  Found with 0.15.1's toast of the first failed write.

## 0.16.0 — 2026-11-08

- The run monitor, a second pane (`/router monitor`): the session's agents as a graph, the main session at the
  root and each agent a box under the one that spawned it, the arrow weighted by the context it was sent
  (estimated from the prompt at 4 characters a token: heavy from 16k, medium from 4k, light below), the box
  carrying its state (RUNNING, QUIET after a minute without a request, DONE with its cost, FAILED), model and
  effort, elapsed and request count; under it the live tail of the agents at work (their last tool calls,
  an error in red) and the run's event log (spawned by whom, done in how long for how much, failed why).
  The same second tick as the agents block redraws it while any agent runs; the command prints the text too.

## 0.15.1 — 2026-11-08

- The pane says which widget version is loaded, and in yellow when the checkout already has another
  (`/reload-plugins` loads it): a pane that looks unchanged after a release no longer leaves the question open.
  `tools/release.py` refuses a tag while the module's version constant and plugin.json differ.
- Failures that were silent now say so: a spawn or routing hook that fails toasts its reason and lets the call
  run as asked; the routed log's first write failure of the session is toasted with its reason (routing stands).

## 0.15.0 — 2026-11-08

- Routing no longer rewrites the Agent tool's input. The decision is kept for the spawn the call makes
  (`agent.spawn` gets the model, and the prompt note for `repo_fix`) and for the subagent's own requests
  (`turn.step` gets the effort). In auto mode a tool input a plugin changes loses the classifier's review
  and the call is bounced once ("issue the Agent call once more"); every routed call paid that bounce.
  The agents block shows the routed effort from the spawn on. Ask, off, escalation and the routed log
  are unchanged.

## 0.14.1 — 2026-11-08

- The agents block names itself before any subagent has run: the full pane and `/router check` carry one
  dim line saying where the rows will appear; the glance stays as short as before.

## 0.14.0 — 2026-11-08

- The agents block: the subagents running in this session, one row each like a connection monitor
  (type, model and effort, measured family, task, requests so far, elapsed), children under their
  parent, a spinner in the header while any runs, a row quiet for a minute in yellow, the glance capped
  at 6 rows with "+N more"; a finished agent shows its cost and folds into the header's done count
  (failed ones counted). From `agent.spawn`, `turn.step` and `turn.complete`; a 1-second tick while
  agents run moves the clocks. `/router check` prints the same rows as text.

## 0.13.0 — 2026-11-08

- The pane opens with the session live: turns and their cost as a sparkline, cache hit, the effort gear per
  turn (`·` session, `↓` measured, `↑` back up after errors, `?` would have), the Agent calls routed and
  the families escalated, and the plan gauge (saved of projected). Figures come from the engine's own
  per-turn usage (`turn.complete`), priced from the catalog; no transcript read.
- Main-session effort control (`/router effort advise|auto|off`, `mainEffort` in /config; default advise):
  a prompt that reads as a measured family (a fact lookup, a browser flow, a fix with the test runner)
  runs its requests at the family's measured effort in auto mode; after 3 tool errors in the turn the
  requests go back to the session's own effort ("use the max when the task requires it"). Advise mode
  shows what it would have done and the estimate (results/cell8 effort ratios on the output).
- Escalation with evidence for Agent calls: a routed call that fails, or one re-issued within 10 minutes
  with the same words, escalates its family for the session; the next calls run as asked, the pane and
  the routed log say why (`escalated`).
- The glance shows less: the families line and the long suggestions header moved under Details.
- CI runs `claude plugin validate mod` and `claude plugin test mod`.
- Regression check 2026-11-08 on Claude Code 2.1.319: web_research 6/6 on haiku low.

## 0.12.0 — 2026-11-08

- `/router doctor`: the installation piece by piece (Claude Code, Python, git, checkout, widget version
  and tag, config dir, routed agents applied or missing, agent files loaded and parked, pinned sources,
  transcripts), each `ok` or `to do` with the step; `python3 tools/status.py --doctor` at a terminal.
- Agent files from outside this repository are pinned to their source commit (`/router agents pin <url>`);
  `/router agents check` shows what changed upstream as a diff with flags (a URL, a shell download, a
  secret's name or path, an instruction to hide or to ignore earlier ones, invisible Unicode, a `tools:`
  grant); `/router agents update` takes the unflagged changes, a flagged one only by name with
  `--accept-flags`. Nothing pulls an agent file on its own. A hand edit to a pinned file gets a "to check"
  line; `apply_agents.py` writing one does not.
- Versions are git tags `v<version>`: `python3 tools/release.py` checks the CHANGELOG entry and the clean
  tree, then tags; a version without its tag is a "to check" line; the tests keep plugin.json and the
  newest CHANGELOG entry equal.
- `/router agents` arguments are validated before anything runs (a URL or path for pin, `name.md` for update).
- After `/router prune move`, the agent-list line says the files are parked and that the next sessions
  show the shorter list, instead of asking for the move again.
- Install from a checkout without a push (`claude plugin marketplace add <checkout>`): Claude Code
  reads the widget from the folder; a commit shows after `/reload-plugins`. Documented in both READMEs.

## 0.11.0 — 2026-11-08

- `/router setup`: first run on a machine installs the routed agents and says what the pane shows.
- `/router prune [move|revert]`: the agent files nothing on this machine called, listed, parked in
  `~/.claude/agents.unused` (folders kept), restored.
- What every request carries (agent list, skill list, hook text, MCP instructions, loaded skill bodies),
  measured from the transcripts, with `learned` suggestions; the skill-list line sends you to
  `/skill-doctor` first (Claude Code 2.1.261+ has it) and adds what it lacks.
- Returns after an idle hour get their own line per project, whatever the session size, with what
  Claude Code's own idle compaction (2.1.299+, from 200k tokens) covers and what it does not.
- Agent files in folders under `~/.claude/agents` are found by status, apply and prune.
- `CLAUDE_CONFIG_DIR` honoured by every tool (`tools/claude_home.py`).
- Transcripts without the listing rows are said so under "to check" instead of showing zeros; the rows
  as each Claude Code version writes them are fixtures under `tools/fixtures/`.
- The saving is given as a share of the window's spend too; the consumption figures say they are a
  floor (side requests are not in the transcripts).
- Without Python the pane names the install command for the OS.

## 0.10.1 — 2026-11-03

- The status line shows the context size from the first turn; the per-turn cost joins it from the
  warning size.

## 0.10.0 — 2026-11-03

- A prompt that reads as a different task in a session re-reading a lot per turn gets the numbers and
  an offer to compact down to it.
