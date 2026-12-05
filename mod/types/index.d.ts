export type Family = {
  name: string
  model: string | null
  effort: string | null
  variant: string
  rate: string | null
  cost_per_success: number | null
  can_run: boolean
  why: string
  /** fails_at: the most successes out of `sample` the check would still have called REGRESSED (what a small sample could catch) */
  last_check: { sample: string; successes: string; verdict: string; fails_at?: number | null } | null
  /** the measured step up (routing.json): where an escalated family goes first, before "as asked" */
  step_up?: { model: string; effort: string; rate: string | null; cost_per_success: number | null } | null
}

export type RoutedAgent = { file: string; name?: string; want: string; have: string | null; state: 'applied' | 'drifted' | 'missing' | 'absent' }

export type CatalogPrice = { in: number; out: number; read: number; write_5m: number; write_1h: number }

export type StatusJson = {
  at: string
  platform: string
  claude: string | null
  repo: { path?: string; is_repo: boolean; head?: string; dirty?: number; ahead?: number | null; behind?: number | null; fetched?: boolean }
  routing: { version: number; decided: string }
  families: Family[]
  agents: { files: number; unused: number; routed: RoutedAgent[] }
  /** catalog/models.json rates per Anthropic model id, $ per million tokens; the widget prices tokens from this by exact id */
  catalog: { verified_oldest: string | null; age_days: number | null; prices?: Record<string, CatalogPrice> }
  /** the checkout's widget version (mod/.claude-plugin/plugin.json) and whether tag v<version> exists */
  widget?: { version: string | null; tagged: boolean | null }
  ledger: { usage_last: string | null; regress_last: { date: string | null; claude: string | null } | null }
  advice: string[]
  usage?: Usage
  suggestions?: Suggestion[]
  changes?: { events: Change[]; realized: Realized | null; history?: Realized[] }
  /** tools/savings.py: the months against the first one and the open saving beside its peak; `lines` is the table as text. */
  savings?: { baseline: string | null; saved_total: number; lines: string[]; open: { now: number; peak: number; peak_at: string } | null }
  learned?: { cells: LearnedCell[]; sessions: LearnedSession[]; threshold: number }
  /** the window in weekly slots, oldest first */
  slots?: { since: string; until: string; spend: number; calls: number; struggled: number; routed: number }[]
  /** what the router rewrote in the window, from its own log */
  routed_window?: { n: number; kept: number }
  overrides?: Record<string, Record<string, Override>>
  thresholds?: { price_days: number; ledger_days: number; regress_days: number; prefix_tokens?: number }
  /** models in the window's rows that no family has receipts for */
  unmeasured_models?: { model: string; msgs: number; cost: number }[]
}

/** The last 30 days of interactive work, catalog-priced: headroom on a subscription. */
export type Usage = {
  days: number
  since: string
  main_total: number
  main_out_cost: number
  main_rows: { model: string; effort: string; msgs: number; cost: number; out_cost: number }[]
  subagents_total: number
  subagent_calls: number
  by_class: Record<string, { n: number; cost: number; types: Record<string, number>; models?: Record<string, { n: number; cost: number }>; last?: string }>
  previous: { since: string; main_total: number; subagents_total: number }
  /** catalog $ per day over the window, oldest first: the pane's sparkline */
  daily?: { date: string; cost: number }[]
}

/** One place the window could have consumed less for the same work, with its evidence. */
export type Suggestion = {
  id: string
  /** learned: from this machine's own transcripts (struggle rates, context boundaries), not from the benchmark */
  kind: 'measured' | 'extrapolated' | 'unmeasured' | 'learned'
  title: string
  stake: number
  saving: [number, number] | null
  basis: string
  action: string
  /** estimate against real, from the latest change window (tools/status.py verdicts) */
  real?: { since: string; span?: string; est: number | null; saved: number | null; per_window: number | null; state: string }
  /** the person judged it wrong: hidden from the glance, listed under Details */
  dismissed?: boolean
}

export type RateLimit = { kind: string; percentUsed: number; resetsAt?: string }

/** One project and class of Agent call on this machine: how many calls struggled against the rest of the machine. */
export type LearnedCell = {
  project: string; project_key: string; class: string; hot: boolean; rate: number; baseline: number
  n: number; retries: number; error_heavy: number; failed: number; struggled: number; cost: number; examples: string[]
  override: Override | null
}
export type LearnedSession = { project: string; project_key: string; sessions: number; msgs: number; errors: number; compactions: number; per_session: number; ctx_per_msg?: number; read_cost?: number; write_cost?: number; idle_returns?: number; idle_cost?: number }
/** A per-project routing override the person set (tools/overrides.py): applied before the family default. */
export type Override = { model: string; effort: string; since: string; why?: string }

/** A routing change recorded on this machine (tools/changes.py): the point the saving is counted from. */
export type Change = { at: string; kind: string; detail: string; projected?: number | null }
export type RealizedSide = { n: number; cost: number; per_call: number | null; tok_per_call?: number | null; per_mtok?: number | null; models: Record<string, number> }
export type RealizedMainSide = { msgs: number; cost: number; per_msg: number | null; tok_per_msg?: number | null }
/** What the transcripts saved since the last change: cost per unit of the same work before vs after, times the units after. */
export type Realized = {
  since: string
  /** the next change, which closes this window; null while it runs to now */
  until?: string | null
  /** how long the window is, as text */
  span?: string
  kind: string
  what: string
  projected?: number | null
  days: number | null
  /** saved: the same-work figure when `same_work` (the after tokens priced at `ref_model`, minus actual), else per call */
  classes: { class: string; family: string | null; before: RealizedSide; after: RealizedSide; saved: number | null; saved_per_call?: number | null; same_work?: boolean; ref_model?: string | null; vs_baseline?: number | null; baseline_per_call?: number | null; check: { sample: string; successes: string; verdict: string } | null }[]
  /** scored: false when the change was to the Agent calls (routing, override, apply), whose window shows the main sessions' delta but does not credit it */
  main: { before: RealizedMainSide; after: RealizedMainSide; saved: number | null; saved_per_msg?: number | null; same_work?: boolean; ref?: [string, string] | null; vs_baseline?: number | null; baseline_per_msg?: number | null; scored?: boolean; rows: { model: string; effort: string; before: { msgs: number; per_msg: number } | null; after: { msgs: number; per_msg: number } | null }[] }
  saved: number
  /** what `saved` counts: 'agents' for a change to the Agent calls, 'all' for a mark */
  scored?: 'agents' | 'all'
  /** against the baseline before the first change: what all the changes did together */
  vs_baseline?: number
  baseline_since?: string
}

/** The last status read: the JSON when the script ran, else why not. */
export type Status = {
  at: number
  json: StatusJson | null
  error: string | null
  rateLimits: RateLimit[]
  /** '' when the configured checkout served the read; 'marketplace clone' when the clone the plugin install made did */
  where: string
}

/** One Agent call the router saw: what was asked, which measured family covered it, what ran. */
export type Routed = {
  at: number
  agent: string
  family: string
  from: string
  to: string
  /** auto: rewritten without asking; routed: the person chose it; kept: the person kept what was asked, or no one could be asked;
   * escalated: the family was struggling, so the call ran on its step up or as asked; floor: the risk floor kept it as asked;
   * shadow: shadow mode logged what auto would have done; skipped: at the hard pressure line the person skipped an unmeasured call */
  decision: 'auto' | 'routed' | 'kept' | 'escalated' | 'floor' | 'shadow' | 'skipped'
  /** an escalated call sent to the family's measured step up (not as asked) */
  step?: boolean
  description: string
  /** the Agent call's tool_use_id, so the spawn finds its own decision and not an earlier call's with the same words */
  callId?: string
  /** the run (prompt or task) the call was made in: a re-issue is the same call again in the same run */
  runId?: string
}

/** One main-loop turn as the engine reported it: its tokens, the model, what the effort gear did, and what the turn held. */
export type Turn = {
  at: number
  turnId: string
  model: string
  /** the effort the requests ran at (the plan's when applied, else the session's) */
  effort: string
  /** the session's own effort, as the first request of the turn named it */
  sessionEffort: string
  in: number
  out: number
  cacheRead: number
  cacheWrite: number
  /** catalog $ of the turn (cache writes at the 1h multiplier) */
  cost: number
  errors: number
  agentCalls: number
  routed: number
  /** the measured family the prompt read as, when any */
  family: string | null
  /** same: ran at the session's effort; down: at the family's measured effort; up: back to the session's after tool errors */
  gear: 'same' | 'down' | 'up'
  /** advise mode: the effort the turn would have run at */
  advised: string | null
}
/** One subagent of this session: started by an Agent call (or a workflow), running until its turn completes. */
export type RunningAgent = {
  id: string
  /** the agent that spawned it; null from the main loop */
  parent: string | null
  type: string
  description: string
  model: string
  effort: string
  /** the effort the router decided for it, set on each of its requests; null when the call was not routed */
  wantEffort: string | null
  family: string | null
  startedAt: number
  /** model requests so far */
  steps: number
  /** when the last request began; a row quiet for a minute is marked */
  lastStepAt: number
  /** when its run ended; null while it runs */
  done: number | null
  /** catalog $ of the run, known when it ends */
  cost: number | null
  out: number
  /** the run ended in an error or a refusal */
  failed: boolean
  /** the run was aborted (stopped by the person or the session) before it answered */
  stopped: boolean
  /** tokens the spawn sent it, estimated from the prompt (4 characters per token): the arrow weight in the run monitor */
  ctx: number
  /** its number in the run, 1 upward, as the monitor labels it; a resumed agent (the same id spawned again) keeps its number */
  n: number
  /** 1 for the first run of this id, 2 for its first resume, and so on */
  run: number
  /** its last tool calls, newest last: the monitor's live tail */
  recent: Recent[]
  /** the run (task) this agent belongs to: turn:<id> for the prompt that spawned it, task:<slug> under a named task */
  runId: string
  /** what the Agent call asked for ("inherit", "opus high", as the routed log says it), the model and effort behind it: the Routing frame and its as-asked estimate */
  asked: string
  askedModel: string
  askedEffort: string
  /** the router's decision on the call; floor: the risk floor kept it as asked; null when nothing measured covered it */
  decision: 'auto' | 'routed' | 'kept' | 'escalated' | 'floor' | 'shadow' | 'skipped' | null
  /** a Bash call of its own ran a test command (the runner-in-the-loop condition of a routed fix) */
  ranTests?: boolean
  /** a routed agent that ended without the condition its family was measured under, or with an empty result */
  unverified?: string | null
  /** its tokens when the run ended, so the as-asked cost can be estimated at catalog prices */
  usage: { input_tokens: number; output_tokens: number; cache_read_input_tokens: number; cache_creation_input_tokens: number } | null
  /** its final answer, the first 2000 characters, kept for the run's report */
  answer: string
}
/** One run (task): the agents a prompt spawned, or everything under a named task. */
export type RunMeta = {
  id: string
  startedAt: number
  /** null while an agent of it still runs (or the named task is open) */
  endedAt: number | null
  /** the prompt's first 120 characters, or the task's name */
  prompt: string
  name: string | null
  agentN: number
  cost: number
  failedN: number
  stoppedN: number
  /** the file it was saved to under <config>/model-router/runs, once saved */
  saved: string | null
}
/** A run saved on this machine, as tools/runs.py lists it. */
export type SavedRun = { file: string; id: string; startedAt: number; prompt: string; name: string | null; agentN: number; cost: number; source: 'live' | 'transcript' }
/** One tool call of a subagent, as the monitor's tail shows it. */
export type Recent = { at: number; text: string; err: boolean }
/** One line of the run's event log. */
export type RunEvent = { at: number; text: string; color?: string; runId: string }
/** The main session itself, for the monitor's root box and its panel: at work since a turn began, its last tool calls. */
export type MainLive = { busy: boolean; since: number; lastAt: number; recent: Recent[] }
/** The session as it runs: the turns so far, the families escalated (the reason), the agents running and the last that finished. */
export type Live = { turns: Turn[]; escalated: Record<string, string>; /** when each family was escalated; one expires after ESCALATE_MS */ escalatedAt: Record<string, number>; /** 1: its calls go to the measured step up; 2: as asked */ escalatedRung?: Record<string, number>; agents: Record<string, RunningAgent>; finished: RunningAgent[]; doneN: number; doneCost: number; failedN: number; stoppedN: number; events: RunEvent[]; nextN: number; runs: RunMeta[]; task: string | null; main: MainLive }

/** A prompt that read as a different task in a session already re-reading a lot per turn, and what was done. */
export type Switch = { at: number; ctx: number; why: string; action: 'compacted' | 'kept' | 'asked' }

/** One command the widget is running or last ran, with its output. */
export type Job = { name: string; lines: string[]; isRunning: boolean; exitCode: number | null; startedAt: number }

declare module 'claude-code' {
  interface PluginState {
    'model-router': { status: Shaped<Status | null>; job: Shaped<Job | null>; routed: Shaped<Routed[]>; details: Shaped<boolean>; switches: Shaped<Switch[]>; live: Shaped<Live>; tick: Shaped<number>; monitorView: Shaped<'graph' | 'list' | 'outline' | 'boxes' | 'timeline'>; monitorZoom: Shaped<boolean>; monitorUnfold: Shaped<boolean>; monitorRun: Shaped<string | null>; monitorHistory: Shaped<boolean>; monitorRouting: Shaped<boolean>; savedRuns: Shaped<SavedRun[]> }
  }
}
