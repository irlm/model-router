# What is still open (2026-12-05)

The benchmark and the widget are described in `README.md`; what each version changed is in
`CHANGELOG.md` (the widget) and the `results/<cell>/` readings (the measurements). This file keeps only
what is not done. The history of the earlier plan, written on 2026-10-31, is below under "Done".

## Open

1. **A calibrated prose judge for the research notes.** `bench/research_synthesis` is graded in code on
   facts and sources (cell 9); the quality of the prose is not graded at all. A rubric or pairwise judge
   calibrated against a dozen hand-read notes would let the family rank models, not only admit them.
2. **A capability tier that can rank a new model.** Every decided family sits at or near its ceiling
   for every Claude tier (`fix_bug` hard set included), so a new model is admitted or not, never
   ranked. Tasks in the 30 to 70% band are what rank models.
3. **The price of a wrong answer.** The step-up rule prices a wrong answer by assertion ("18x a
   session"), not by measurement. The per-machine "learned" data (re-issued, error-heavy and failed
   calls, `tools/status.py`) is the raw material; nothing turns it into a measured price yet.
4. **Browser work as the agent file describes it.** Screenshots, visual judgement, exploratory testing
   are unmeasured; `bench/browser_flow` measures a scripted checklist.
5. **The Codex runner arm** cannot run inside Codex's sandbox (ptrace); only with `--codex-full-access`,
   which lets the model act as the user on the whole machine, so it runs only on the user's say.
6. ~~The monthly ledger runs itself on Linux only.~~ Closed in widget 0.31.0: the widget writes the ledger on any OS
   when the last one is a month old (a checkout that never wrote one is left to `/router ledger`).
7. **Main-session effort is measured by extrapolation.** `/router effort auto` applies the measured
   families' effort to main-session turns that read as one of them; the cell 8 effort ratios come from
   subagent fixes, not from main sessions on the user's own repositories.
8. **The widget's tests run on Linux in CI**, the author's machines are macOS and Windows; the path
   handling (home directory, project key, Python on PATH) is exercised there by use, not by CI.

### From the 2026-11-18 review pass

Three readers went over the code, the features and the field. The nine defects they found are fixed in widget 0.30.1,
widget 0.31.0 implemented what paid (the step up before "as asked", the regressed-family suspension, the risk floor, the
runner check on routed fixes, the burn rate and the pressure line, the stale-model alarm, the on-machine Opus-against-Fable
rows, the `other` bucket line, the check's floor, the self-writing ledger, the lookup guard), and widget 0.32.0 closed the
rest (the prefix share and the delegation break-even, shadow mode and `replay`, the escalation rung for every family with
one measured, the hard pressure line, the command names). What the pass leaves open is measurement, not code:

9. **A rung for browser_flow and research_synthesis.** Sonnet drove 37/42 browser flows, under haiku's rate; opus wrote
   12/12 research notes, under the twenty trials a rung needs. Their escalation goes straight to "as asked" until a run
   of each family's tasks on another model (`decide.py --dry-run` prices it).
10. **The prefix share is an estimate.** It prices 23k tokens (`results/prefix`) at the agent's model rates from the request
   count; the subagent's own prefix was not measured apart from the main session's. `tools/fixed_text.py` on subagent
   transcripts would give the number.

### From the 2026-11-26 review pass

Four readers (`docs/reviews/2026-11-26-pass.md`): the widget, the Python data side, the subagents against the current Claude Code
docs, the field since 2026-11-18. Widget 0.33.0 closed the confirmed defects (`CHANGELOG.md`). Still open from it:

11. ~~The `{ deny }` shape at the hard line is unverified on the engine.~~ Settled in 0.35.0 from the engine's types. As found: A skipped call returns `{ deny: ... }` from the
    `tool.call` hook; the widget's types have no `deny` and the test treats the skip as a thrown error. If the engine hands a
    returned object to the main model as the tool result, it gets a stringified object, not a denial. One spawn at a full window
    on the installed CLI settles it; the engine's hook types are not in the checkout.
12. **Small widget items:** closed in 0.34.2 and 0.35.0 but one: two Explore calls 30 s apart sharing half their words read as
    a re-issue (item 21). `prefixShareOf` still restates `status.py prefix_cost_share` for the agent that is running (the size
    it uses comes from `status.py` now).
13. **Small Python items left:** an Agent call inside a subagent file registers with the subagent file as its session; the
    date format is written in three files; the subagent's own prefix write is still unmeasured (item 10). Haiku 5.5 prompts over 100k tokens pay five times
    the rate and the catalog does not model it (a browser flow with a long context is under-priced).
14. **From the field** (section 7 of the pass): failure causes classified before a bound or an escalation is charged (AutoMode
    0.12; item 3 is its consumer); a user-set maximum tier and a delegation spend cap beside the pressure lines (crisnahine,
    frugal); a cooldown for a model that errors or is out of quota (crisnahine, lusignan); a cold-send guard on the context
    warning (AutoMode); a delegated-share-of-session line from the OTel attributes 2.1.331 added (frugal). Escalation on the
    main model's re-issue is no longer unique (crisnahine's "Redo:" marker, a fixed ladder); Wilson bounds with the runner
    ablation, the regression suite per Claude Code version and the run graph still are.

### From the 2026-12-05 pass

One reader over the field (READMEs only, no source read) and the code after an upgrade from 0.24.0; widgets 0.34.2 and 0.35.0
have what was code (`CHANGELOG.md`). Nothing public combines a measured per-family table, the hook that applies it and the limit
accounting; the nearest are furkanzt/claude-agenting (a measured table and a gate) and robertanton81/claude-subagent-router (a
classifier hook, an evaluation method with no results yet).

Closed in 0.35.0: item 11 (the `{ deny }` shape is the engine's own, from its types); item 15 in code (a workflow's agents are
routed on the spawn; no workflow has been run with the pane open yet, so the effort on their requests is untested live); item 16
as a rule (`decide.py --unit task`, `--min-saving`, the `silent` families named); of item 12 the report's folder and the
error-ended agent; of item 13 the skip keys, `fmt_cand`, `sh()`; most of item 20.

Still open:

15. ~~Workflow `agent()` calls~~ routed in 0.35.0. One workflow run with the pane open confirms the effort reaches their requests.
16. **Which unit decides the silent families.** By task, web_research goes to sonnet low (0.87 against haiku's 0.83 over 26
    tasks; by run haiku holds at 76/78). Sonnet has one trial per task there and haiku three, so the comparison is thin either
    way: two more sonnet trials (about $3) would settle it before the unit is changed.
17. **What a model or effort switch costs in rewritten cache.** claude-cache-audit assigns each cache rebuild a cause
    (compaction, model switch, expired TTL, prefix change) with its premium over a read; the realized saving here does not
    subtract it. The monthly record (`tools/savings.py`) has the writes in it, so a switch that rewrote more shows there as cost.
18. **Where each number comes from.** Claude-Code-Usage-Monitor tags every figure official, local estimate or unknown. The pane
    says "catalog prices" on its totals; no figure is set beside Claude Code's own cost tally.
19. **The router judged whole.** Arms off, forced cheap, shadow and enforced on whole sessions (claude-subagent-router's method).
    The monthly record is the observational version of it: no arm, so what it shows is the mix, not the cause.
20. **25 type warnings left in `mod/tests`** (the `turn.step` and `process.spawn` mocks, `text` possibly undefined, two tool
    calls with a loose input): the 65 tests pass.
21. **The re-issue test reads three to five words.** "find the parser again" and "find the parser for yaml" share the same
    two words in three with "find the parser": a description cannot tell a repeat from a neighbour. The prompt would; the
    routed rows do not keep it (item 12).
22. **What the suggestions do not learn from.** A dismissed suggestion and a verdict of "wrong so far" change nothing in the
    next estimate; the struggle rate per project and class is the only thing a machine teaches its own routing.

## Done, from the 2026-10-31 plan

The plan listed twelve gaps; what closed each one:

- Unused agent files pruned (prefix 40k → 23k tokens, `results/prefix`; `tools/prune_agents.py`,
  `/router prune`); what every request carries measured under five harness settings (`tools/fixed_text.py`).
- A family on a real, private repository (`bench/repo_fix`) with the effort sweep: Opus and Fable fix
  24/24 at low, high and xhigh; xhigh costs 1.3-1.5x low; Haiku low with the runner 72/72 at 1/70 of Fable.
- The ledger: `tools/ledger.py` (monthly, `~/.claude/model-router/ledger/usage-<date>.md` since widget 0.34.0; the entries were committed before that), `/router ledger`, the per-change
  saving measured on the user's own transcripts (projected, realized, regress).
- Web research measured with a citation checker (`bench/web_research`, Haiku 76/78 at 1/17 of Fable
  xhigh) and the research-notes family graded on facts and sources (cell 9, Sonnet low).
- Wilson intervals and pass^k in `report.py` and `decide.py`, `--rule lower` the default.
- The saturated cells are the regression suite (`regress.py`, run on every Claude Code update, with the
  version and the prefix recorded; `/router recheck`).
- One paraphrase per family (no effect); the find-feature families on a private tree (no contamination
  effect).
- Routing applied automatically: the widget routes each Agent call (ask, auto, off), applies the decision
  on the subagent's spawn and requests, escalates a family on a failed or re-issued call, learns struggles
  per machine, takes per-project overrides, and shows the rate-limit windows, the 30-day consumption, the
  suggestions with their evidence, the agents as they run and the run monitor.

## What the public work misses, and this repo has

The field in 2026-11 (a search on 2026-11-18): GitHub lists twenty-odd "route Claude Code subtasks to the cheapest
model" projects created in 2026, two named `model-router`; a dozen subagent monitors and cost dashboards; the
gateways (OpenRouter's auto router picks model and effort, LiteLLM routes by cost with cooldowns and a classifier).
Nothing found verifies its methodology beyond its own README; the closest in rigour are AutoMode (an end-to-end
session benchmark graded by hidden tests, a 90% interval on the cost ratio) and cc-model-router (48 runs, no
intervals). What they have and this repo lacks is listed above (items 12 to 16); what this repo has and none of
them does: a routing decided by Wilson lower bounds and cost per success with a runner-in-the-loop ablation, a
regression suite on every Claude Code update with the version and the prefix recorded, the saving of each change
measured on the user's own transcripts against its projection, the escalation on the main model's re-issue, the
context-weighted run graph. Claude Code itself shipped no automatic model or effort selection (`/effort auto`
clears the saved level); its `/usage` attributes recent usage to subagents, skills and plugins with a one-key fix,
which overlaps the Suggestions frame.


- **Leaderboards** (Terminal-Bench, Artificial Analysis, HAL) now publish cost per task, tokens,
  model-plus-harness pairs and confidence intervals, and Artificial Analysis lists effort
  variants. They measure their tasks on their harness. They cannot know this machine's 23k-token
  prefix, which sets the cost floor on short tasks, or whether a test runner is in the loop.
- **Cost-of-Pass** formalises the metric used here (expected cost of a correct answer, with a
  frontier across models) on question-answer datasets. No agent loop, no harness, no runner
  ablation.
- **Routers** (RouteLLM, Not Diamond, Martian; RouterArena as the neutral benchmark) are
  per-query classifiers on single-turn questions, ranked by accuracy against cost per 1k queries.
  RouterArena found no router best on all metrics and the commercial ones over-picking expensive
  models. A router cannot see your checker; Claude Code offers no per-call router in its settings, so
  the widget does it from the plugin hooks (the spawn's model, the subagent's effort).
- **Anthropic's own guidance** says "use Haiku for simple subagent tasks" and gives no rule for
  which tasks. This repo has a rule with numbers, and the runner finding (write-tests 4/10 to
  10/10 on Fable once the runner is in the loop) at a size nobody publishes.

## Sources

The field, 2026-11-18 (routers for Claude Code subtasks): AutoMode https://github.com/mralexivy/AutoMode (risk floor,
cache-rewrite break-even, hidden-test session benchmark); frugal https://github.com/ThomasLangbroek/frugal
(verification gate, budget thermostat, delegation floor); cc-model-router https://github.com/misterkante/cc-model-router
(`--verify` gate with escalation on the failure output); jev-router https://github.com/FrancoisChastel/jev-router
(execution-signal escalation, tier cap at 80/95% of the window, shadow mode and replay); claude-auto-model
https://github.com/danniely/claude-auto-model; NadirClaw https://github.com/NadirRouter/NadirClaw (answer verifier,
fallback chain, budgets). Monitors: subagent-monitor https://github.com/blogchik/subagent-monitor (live transcript),
claude-flightdeck https://github.com/scasella/claude-flightdeck, claude-dashboard https://github.com/uppinote20/claude-dashboard
(burn rate, depletion time, budget alerts), claude-code-observatory https://github.com/vladsawyer/claude-code-observatory
(session replay, anomaly flags), Claude-Code-Agent-Monitor https://github.com/hoangsonww/Claude-Code-Agent-Monitor.
Usage trackers: ccusage https://github.com/ryoppippi/ccusage, Claude-Code-Usage-Monitor
https://github.com/Maciek-roboblog/Claude-Code-Usage-Monitor (burn rate, P90 limit inference), ccstatusline
https://github.com/sirmalloc/ccstatusline (block forecast, cache TTL countdown). Gateways: OpenRouter auto router
https://openrouter.ai/docs/features/model-routing, LiteLLM routing https://docs.litellm.ai/docs/routing. Benchmarks:
LLMRouterBench https://arxiv.org/html/2601.07206 (newer than RouterArena). The subagent tax (Systima, 2026-07-22):
https://systima.ai/blog/subagent-tax.


- Cost-of-Pass: https://arxiv.org/abs/2504.13359
- RouterArena (ICLR 2026): https://proceedings.iclr.cc/paper_files/paper/2026/file/4987bb24bc53c198785922d1bd9e18cf-Paper-Conference.pdf
- Anthropic, Demystifying evals for AI agents: https://anthropic.com/engineering/demystifying-evals-for-ai-agents
- Claude Code subagent docs (frontmatter `model`, `effort`, description budget): https://code.claude.com/docs/en/sub-agents
- Terminal-Bench leaderboard: https://www.tbench.ai/leaderboard
- Artificial Analysis (cost per task, effort variants): https://artificialanalysis.ai/
- An Empirical Study of Harness Design for Coding Agents: https://arxiv.org/abs/2609.20804
- Efficient Benchmarking of AI Agents: https://arxiv.org/abs/2603.23749
