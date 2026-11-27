import { expect, mock, test } from 'claude-code/testing'

export const STATUS = {
  at: '2026-11-01T12:00', platform: 'Linux', claude: '2.1.316',
  repo: { is_repo: true, head: 'abc1234', dirty: 0, ahead: 0, behind: 0, fetched: false },
  routing: { version: 1.1, decided: '2026-11-01' },
  families: [
    { name: 'find_feature', model: 'haiku', effort: 'low', variant: '', rate: '214/216', cost_per_success: 0.0046, can_run: true, why: '',
      last_check: { sample: '6', successes: '6', verdict: 'ok' }, step_up: { model: 'sonnet', effort: 'low', rate: '144/144 over 2 cold trials', cost_per_success: 0.1173 } },
    { name: 'fix_bug', model: 'haiku', effort: 'low', variant: 'kunit', rate: '16/21', cost_per_success: 0.0158, can_run: false,
      why: 'needs a kernel worktree', last_check: null },
  ],
  agents: { files: 6, unused: 179, routed: [{ file: 'web-researcher.md', name: 'Web Researcher', want: 'haiku low', have: 'haiku low', state: 'applied' },
    { file: 'testing-evidence-collector.md', want: 'haiku low', have: null, state: 'absent' }] },
  catalog: { verified_oldest: '2026-10-06', age_days: 26 },
  ledger: { usage_last: '2026-11-01', regress_last: { date: '2026-11-01', claude: '2.1.316' } },
  timer: { kind: 'systemd', installed: true, next: 'Tue 2026-12-01 09:00:00 EST' },
  advice: ['prices verified 40 days ago: check the sources'],
  usage: { days: 30, since: '2026-10-02', main_total: 517.2, main_out_cost: 133.1,
    main_rows: [{ model: 'claude-opus-5-5', effort: 'medium', msgs: 2152, cost: 258.86, out_cost: 53.1 }],
    subagents_total: 74.75, subagent_calls: 20, by_class: { 'research-synthesis': { n: 19, cost: 73.12, types: { 'general-purpose': 19 } } },
    previous: { since: '2026-09-02', main_total: 491.9, subagents_total: 7.8 },
    daily: [{ date: '2026-10-28', cost: 1 }, { date: '2026-10-29', cost: 2 }, { date: '2026-10-30', cost: 4 }, { date: '2026-10-31', cost: 6 }, { date: '2026-11-01', cost: 8 }] },
  suggestions: [{ id: 'effort', kind: 'extrapolated', title: 'main sessions at high/xhigh effort: $225 in 30 days', stake: 225,
    saving: [72, 72], basis: 'results/cell8 sweep', action: 'claude --effort low' }],
  changes: { events: [{ at: '2026-10-30T10:00Z', kind: 'apply', detail: 'agents: web-researcher.md', projected: 25 }],
    history: [{ since: '2026-10-30T10:00Z', until: null, span: '2.0 days', kind: 'apply', what: 'agents: web-researcher.md', projected: 25, days: 2, classes: [],
      main: { before: { msgs: 1, cost: 1, per_msg: 1 }, after: { msgs: 1, cost: 1, per_msg: 1 }, saved: 0, rows: [] }, saved: 12.59 },
      { since: '2026-10-28T09:00Z', until: '2026-10-30T10:00Z', span: '2.0 days', kind: 'mark', what: 'effort low', projected: null, days: 4, classes: [],
      main: { before: { msgs: 100, cost: 12, per_msg: 0.12 }, after: { msgs: 100, cost: 13.2, per_msg: 0.132 }, saved: -1.2,
        rows: [{ model: 'claude-fable-5-1', effort: 'xhigh', before: { msgs: 100, per_msg: 0.12 }, after: { msgs: 100, per_msg: 0.132 } }] }, saved: -1.2 }],
    realized: { since: '2026-10-30T10:00Z', until: null, span: '2.0 days', kind: 'apply', what: 'agents: web-researcher.md', projected: 25, days: 2,
      classes: [{ class: 'code-explore', family: 'find_feature', saved: 7.69, check: { sample: '6', successes: '6', verdict: 'ok' },
        same_work: true, ref_model: 'claude-opus-5-5',
        before: { n: 16, cost: 24.71, per_call: 1.544, per_mtok: 13.08, tok_per_call: 118000, models: { 'claude-opus-5-5': 16 } }, after: { n: 5, cost: 0.03, per_call: 0.006, per_mtok: 0.063, tok_per_call: 95000, models: { 'claude-haiku-5-5': 5 } } }],
      main: { before: { msgs: 2000, cost: 234, per_msg: 0.117, tok_per_msg: 12000 }, after: { msgs: 140, cost: 11.48, per_msg: 0.082, tok_per_msg: 15000 }, saved: 4.9, same_work: true, rows: [] }, saved: 12.59 } },
}

export const PANE = {
  plugin: 'model-router',
  component: 'Pane',
  requestId: 'model-router',
  props: { title: 'Model router', isFocused: false, bodyColumns: 100, placement: 'dock', scroll: { offset: 0, bodyRows: 40 }, view: {} },
} as const

export const ok = { exitCode: 0, stderr: '', isStdoutTruncated: false, isStderrTruncated: false }
export const RUN = { origin: { kind: 'composer' }, presentation: { isFullscreen: false, columns: 120 } } as const
/** Lets a job's detached loop (process.spawn, then the refresh) run to its end before the next command. */
export const settled = () => new Promise(r => setTimeout(r, 20))

export const PAST = [
  'Find where the config parser loads the yaml schema and reports validation errors with line numbers',
  'The include directive in the parser should resolve relative paths from the document root, not the cwd',
  'Write a unit test for the grammar tokenizer covering quoted strings, escapes and multiline literals',
  'Why does the loader cache stale schema versions after a reload; trace the invalidation path',
]
export type On = Parameters<NonNullable<Parameters<typeof test>[2]>>[1]
export const ROUTING_MOCKS = (on: On, seen: Record<string, unknown>[], ask: 'deny' | string) => {
  on('command.register', () => ({ value: { command: 'router' } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  mock.clock(on, { now: 1_762_000_000_000 })
  mock.env(on, { HOME: '/home/me' })
  on('fs.exists', () => ({ value: true }))
  on('process.run', (_, e) => ({
    value: e.argv[1] === '--version' ? { ...ok, stdout: 'Python 3.13.0' } : { ...ok, stdout: JSON.stringify(STATUS) },
  }))
  on('ui.status', () => ({ value: undefined }))
  on('ui.toast', () => ({ value: undefined }))
  on('tool.call', (_, e) => {
    seen.push(e as unknown as Record<string, unknown>)
    if (e.tool === 'AskUserQuestion') return ask === 'deny' ? { deny: 'no one to ask' } : { result: { questions: e.questions, answers: { [e.questions[0]?.question ?? '']: ask, [e.questions[0]?.header ?? '']: ask } } }
    return { result: {} }
  })
  SPAWN_MOCKS(on, seen)
}
/** The engine side of a spawn and a subagent's request, recorded in `seen` as `$spawn` and `$step` rows: what the subagent runs on. */
let spawned = 0
export const nextSpawn = () => ++spawned
export const SPAWN_MOCKS = (on: On, seen: Record<string, unknown>[]) => {
  on('agent.spawn', (_, e) => { seen.push({ tool: '$spawn', ...e }); return { model: e.model ?? 'claude-fable-5-1', agentId: `a${++spawned}` } })
  on('turn.step', async function* (_, e) { seen.push({ tool: '$step', ...e }); return { turnId: e.turnId, index: e.index, answer: '', toolUses: [] } })
}
/** The spawn an Agent call makes, as the engine reports it. */
export const spawnOf = (call: { tool_use_id?: string; prompt: string; description: string; subagent_type?: string }) =>
  ({ tool_use_id: call.tool_use_id ?? 'tu', prompt: call.prompt, description: call.description, subagentType: call.subagent_type ?? 'general-purpose', provider: { kind: 'model' }, parentModel: 'claude-fable-5-1' } as const)
/** A path as the test wrote it: the engine on Windows resolves it to D:\\home\\me\\... before the mocks see it. */
export const posix = (p: string) => p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')
export const spawnSeen = (seen: Record<string, unknown>[]) => seen.filter(x => x.tool === '$spawn').at(-1) as { model?: string } | undefined

export const EXPLORE = { tool: 'Agent', tool_use_id: 'tu-explore', description: 'find the parser', prompt: 'Find where the config file is parsed and report the function.', subagent_type: 'Explore' } as const

export const LIVE_MOCKS = (on: On, seen: Record<string, unknown>[], steps: unknown[], failing: string | null, runsJson: unknown[] | null = null, extraFamilies: unknown[] = []) => {
  on('command.register', () => ({ value: { command: 'router' } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  mock.clock(on, { now: 1_762_000_000_000 })
  mock.env(on, { HOME: '/home/me' })
  on('fs.exists', () => ({ value: true }))
  // the status this machine would read: find_feature and fix_bug as the shared fixture, plus web_research decided at haiku low
  const LIVE_STATUS = { ...STATUS, families: [...STATUS.families, { name: 'web_research', model: 'haiku', effort: 'low', variant: '', rate: '76/78', cost_per_success: 0.0197, can_run: true, why: '', last_check: null }, ...extraFamilies] }
  on('process.run', (_, e) => ({ value: e.argv[1] === '--version' ? { ...ok, stdout: 'Python 3.13.0' } : e.argv[1] === 'tools/runs.py' ? { ...ok, stdout: e.argv.includes('--json') ? JSON.stringify(runsJson ?? []) : `${(runsJson ?? []).length} saved` } : { ...ok, stdout: JSON.stringify(LIVE_STATUS) } }))
  on('ui.status', () => ({ value: undefined }))
  on('ui.toast', () => ({ value: undefined }))
  on('session.model', () => ({ value: 'claude-fable-5-1' }))
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('turn.step', async function* (_, e) { steps.push(e.effort); return { turnId: e.turnId, index: e.index, answer: '', toolUses: [] } })
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('tool.call', (_, e) => { seen.push(e as unknown as Record<string, unknown>); return failing && e.tool === failing ? { result: {}, isError: true } : { result: {} } })
}
/** A streaming event's hooks run as its stream is read: read it to the end. */
export const drain = async (st: AsyncIterable<unknown>) => { for await (const _ of st) { /* chunks */ } }
export const USAGE = { model: 'claude-fable-5-1', input_tokens: 1000, output_tokens: 2000, cache_read_input_tokens: 100000, cache_creation_input_tokens: 0 }

export const MONITOR_PANE = { plugin: 'model-router', component: 'Pane', requestId: 'model-router-monitor', props: { title: 'Agent run', isFocused: false, bodyColumns: 150, placement: 'dock', scroll: { offset: 0, bodyRows: 40 }, view: {} } } as const

export const CUSTOM_MOCKS = (on: On, seen: Record<string, unknown>[], statusJson: unknown, clock: { now: number }, pinned: (string | undefined)[] = [], failing: string | null | ((e: { tool: string }) => boolean | Promise<boolean>) = null, argvs: string[] = [], answer: string | null = null) => {
  on('command.register', () => ({ value: { command: 'router' } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('clock.now', () => ({ value: clock.now }))
  on('clock.every', () => ({ value: undefined }))
  mock.env(on, { HOME: '/home/me' })
  on('fs.exists', () => ({ value: true }))
  on('process.run', (_, e) => { argvs.push(e.argv.join(' ')); return { value: e.argv[1] === '--version' ? { ...ok, stdout: 'Python 3.13.0' } : { ...ok, stdout: JSON.stringify(statusJson) } } })
  on('ui.status', (_, e) => { pinned.push(e.text); return { value: undefined } })
  on('ui.toast', () => ({ value: undefined }))
  on('session.model', () => ({ value: 'claude-fable-5-1' }))
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('tool.call', async (_, e) => {
    seen.push(e as unknown as Record<string, unknown>)
    if (e.tool === 'AskUserQuestion') return answer === null ? { deny: 'no one to ask' } : { result: { questions: e.questions, answers: { [e.questions[0]?.question ?? '']: answer, [e.questions[0]?.header ?? '']: answer } } }
    const fail = typeof failing === 'function' ? await failing(e as { tool: string }) : failing !== null && e.tool === failing
    return fail ? { result: {}, isError: true } : { result: {} }
  })
  on('process.spawn', async function* (_, e) { argvs.push(e.argv.join(' ')); yield { stream: 'stdout', text: 'ok\n' }; return { value: { code: 0 } } })
  SPAWN_MOCKS(on, seen)
}

export const FIXES = { name: 'repo_fix', model: 'haiku', effort: 'low', variant: 'vitest', rate: '72/72', cost_per_success: 0.0071, can_run: true, why: '', last_check: null }
