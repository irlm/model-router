import { expect, test } from 'claude-code/testing'
import { STATUS, RUN, CUSTOM_MOCKS, LIVE_MOCKS, drain, settled, spawnOf, spawnSeen } from './helpers'

// repo_fix with a measured step up: an escalation from haiku goes to sonnet low first.
const FIXES_SU = { name: 'repo_fix', model: 'haiku', effort: 'low', variant: 'vitest', rate: '72/72', cost_per_success: 0.0071, can_run: true, why: '', last_check: null,
  step_up: { model: 'sonnet', effort: 'low', rate: '24/24', cost_per_success: 0.097 } }
const fix = (id: string, prompt: string, description: string) => ({ tool: 'Agent', tool_use_id: id, description, prompt, subagent_type: 'general-purpose' } as const)
const NOW = 1_762_000_000_000

/** A routed fix that fails (every Agent call fails in these tests), so repo_fix stands escalated at rung 1 (the step up). */
async function escalateRepoFix($: any, seen: Record<string, unknown>[]) {
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  await $.turn.start({ text: 'fix the parser', turnId: 't1' })
  const first = fix('tu-1', 'Fix the failing test in the parser; run npm test until it passes.', 'fix the parser test')
  await $.tool.call(first)
  await $.agent.spawn(spawnOf(first))
  expect(spawnSeen(seen)?.model).toBe('haiku')
  const check = await $.command.run({ ...RUN, command: 'router', args: 'check' })
  expect(check.text).toContain('escalated: repo_fix')
}

test('a standing escalation does not move a floored fix: the step up is held by the risk floor', { options: { routing: 'auto' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  CUSTOM_MOCKS(on, seen, { ...STATUS, families: [...STATUS.families, FIXES_SU] }, { now: NOW }, [], 'Agent')
  await escalateRepoFix($, seen)
  const risky = fix('tu-2', 'Fix the failing test in the payments migration; run npm test until it passes.', 'fix the payments migration')
  await $.tool.call(risky)
  await $.agent.spawn(spawnOf(risky))
  expect(spawnSeen(seen)?.model).toBeUndefined()                 // not sonnet: the floor holds it as asked
  const { text } = await $.command.run({ ...RUN, command: 'router', args: 'check' })
  expect(text).toContain('[repo_fix] floor  fix the payments migration')
  await settled()
})

test('a standing escalation does not route a family whose last check said REGRESSED', { options: { routing: 'auto' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const st = { ...STATUS, families: [...STATUS.families, { ...FIXES_SU }] }
  CUSTOM_MOCKS(on, seen, st, { now: NOW }, [], 'Agent')
  await escalateRepoFix($, seen)
  st.families[st.families.length - 1] = { ...FIXES_SU, last_check: { sample: '6', successes: '2', verdict: 'REGRESSED' } }   // a recheck ran: the status re-read says so
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  const next = fix('tu-2', 'Fix the failing test in the lexer; run npm test until it passes.', 'fix the lexer test')
  await $.tool.call(next)
  await $.agent.spawn(spawnOf(next))
  expect(spawnSeen(seen)?.model).toBeUndefined()                 // not sonnet: a regressed family runs as asked
  const { text } = await $.command.run({ ...RUN, command: 'router', args: 'check' })
  expect(text).not.toContain('(step up)  [repo_fix]')
  await settled()
})

test('a standing escalation honours the project override', { options: { routing: 'auto' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const st = { ...STATUS, families: [...STATUS.families, FIXES_SU], overrides: { '-': { 'code-change': { model: 'opus', effort: 'low', since: '2026-11-03T10:00Z' } } } }
  CUSTOM_MOCKS(on, seen, st, { now: NOW }, [], 'Agent')
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  await $.turn.start({ text: 'fix the parser', turnId: 't1' })
  const first = fix('tu-1', 'Fix the failing test in the parser; run npm test until it passes.', 'fix the parser test')
  await $.tool.call(first)
  await $.agent.spawn(spawnOf(first))
  expect(spawnSeen(seen)?.model).toBe('opus')                    // the override, and it fails
  const next = fix('tu-2', 'Fix the failing test in the lexer; run npm test until it passes.', 'fix the lexer test')
  await $.tool.call(next)
  await $.agent.spawn(spawnOf(next))
  expect(spawnSeen(seen)?.model).toBe('opus')                    // still the person's choice, not the family's step up
  await settled()
})

const FULL = (clock: { now: number }) => ({ startedAt: 0, context: { tokens: 50000, window: 1000000 }, rateLimits: [{ kind: 'five_hour', percentUsed: 96, resetsAt: new Date(clock.now + 3600_000).toISOString() }] })
const asked = (seen: Record<string, unknown>[]) => seen.some(x => x.tool === 'AskUserQuestion')

test('the hard line asks about a call that would run unmeasured though its words match a family nothing has decided', { options: { routing: 'ask' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const clock = { now: NOW }
  CUSTOM_MOCKS(on, seen, STATUS, clock, [], null, [], 'Run it as asked')
  on('session.usage', () => ({ value: FULL(clock) }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  const note = { tool: 'Agent', tool_use_id: 'tu-rs', description: 'compare the queues', prompt: 'Research three message queues and write up a report comparing them.', subagent_type: 'general-purpose' } as const
  await $.tool.call(note)                                        // research_synthesis is not decided in STATUS: it runs on the session model
  expect(asked(seen)).toBe(true)
  await settled()
})

test('the hard line leaves alone an agent whose file pins haiku', { options: { routing: 'ask' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const clock = { now: NOW }
  const st = { ...STATUS, agents: { ...STATUS.agents, routed: [...STATUS.agents.routed, { file: 'notes-writer.md', name: 'Notes Writer', want: 'haiku low', have: 'haiku low', state: 'applied' }] } }
  CUSTOM_MOCKS(on, seen, st, clock, [], null, [], 'Skip it: answer with what you have')
  on('session.usage', () => ({ value: FULL(clock) }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  const notes = { tool: 'Agent', tool_use_id: 'tu-nw', description: 'draft the notes', prompt: 'Draft the release notes for 2.4 from the changelog.', subagent_type: 'Notes Writer' } as const
  await $.tool.call(notes)
  expect(asked(seen)).toBe(false)                               // it runs on haiku whatever the window: nothing to ask
  expect(seen.some(x => x.tool === 'Agent' && x.description === 'draft the notes')).toBe(true)
  await settled()
})

test('the hard line comes after the override: an override on the class routes the call instead of asking', { options: { routing: 'auto' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const clock = { now: NOW }
  const st = { ...STATUS, overrides: { '-': { other: { model: 'sonnet', effort: 'low', since: '2026-11-03T10:00Z' } } } }
  CUSTOM_MOCKS(on, seen, st, clock)
  on('session.usage', () => ({ value: FULL(clock) }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  const notes = { tool: 'Agent', tool_use_id: 'tu-o', description: 'draft the notes', prompt: 'Draft the release notes for 2.4 from the changelog.', subagent_type: 'general-purpose' } as const
  await $.tool.call(notes)
  await $.agent.spawn(spawnOf(notes))
  expect(spawnSeen(seen)?.model).toBe('sonnet')
  const { text } = await $.command.run({ ...RUN, command: 'router', args: 'check' })
  expect(text).toContain('[override] auto  draft the notes')
  expect(text).not.toContain('[unmeasured]')
  await settled()
})

test('pressure resets when the windows cannot be read: a stale 96% does not keep asking', { options: { routing: 'ask' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const clock = { now: NOW }
  CUSTOM_MOCKS(on, seen, STATUS, clock, [], null, [], 'Skip it: answer with what you have')
  let reads = 0
  on('session.usage', () => { if (reads++ === 0) return { value: FULL(clock) }; throw new Error('usage unavailable') })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })      // the one good read: 96%
  const notes = { tool: 'Agent', tool_use_id: 'tu-n1', description: 'draft the notes', prompt: 'Draft the release notes for 2.4 from the changelog.', subagent_type: 'general-purpose' } as const
  await $.tool.call(notes).catch(() => undefined)                        // the read before this decision fails: no pressure known, no question
  expect(asked(seen)).toBe(false)
  expect(seen.some(x => x.tool === 'Agent' && x.description === 'draft the notes')).toBe(true)
  const { text } = await $.command.run({ ...RUN, command: 'router', args: 'check' })
  expect(text).not.toContain('auto under window pressure')
  await settled()
})

test('the window is re-read before a hard-line decision, not only at refresh and turn end', { options: { routing: 'ask' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const clock = { now: NOW }
  CUSTOM_MOCKS(on, seen, STATUS, clock, [], null, [], 'Skip it: answer with what you have')
  const usage = { pct: 10 }
  on('session.usage', () => ({ value: { ...FULL(clock), rateLimits: [{ kind: 'five_hour', percentUsed: usage.pct, resetsAt: new Date(clock.now + 3600_000).toISOString() }] } }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  await $.turn.start({ text: 'write the notes', turnId: 't1' })
  const a = { tool: 'Agent', tool_use_id: 'tu-a', description: 'draft the notes', prompt: 'Draft the release notes for 2.4 from the changelog.', subagent_type: 'general-purpose' } as const
  await $.tool.call(a)
  expect(asked(seen)).toBe(false)                                        // 10%: nothing to ask
  usage.pct = 96                                                         // the window fills inside the turn
  const b = { ...a, tool_use_id: 'tu-b', description: 'draft the summary', prompt: 'Draft the summary of the sprint from the board.' }
  await $.tool.call(b).catch(() => undefined)
  expect(asked(seen)).toBe(true)
  await settled()
})

test('shadow mode shows what the gate would hold: a floored fix and a regressed family read "as asked", not "would have been routed"', { options: { routing: 'shadow' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const st = { ...STATUS, families: [...STATUS.families, { ...FIXES_SU }] }
  CUSTOM_MOCKS(on, seen, st, { now: NOW })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  const risky = fix('tu-s1', 'Fix the failing test in the payments migration; run npm test until it passes.', 'fix the payments migration')
  await $.tool.call(risky)
  await $.agent.spawn(spawnOf(risky))
  expect(spawnSeen(seen)?.model).toBeUndefined()
  st.families[st.families.length - 1] = { ...FIXES_SU, last_check: { sample: '6', successes: '2', verdict: 'REGRESSED' } }
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  const plain = fix('tu-s2', 'Fix the failing test in the lexer; run npm test until it passes.', 'fix the lexer test')
  await $.tool.call(plain)
  await $.agent.spawn(spawnOf(plain))
  expect(spawnSeen(seen)?.model).toBeUndefined()
  const { text } = await $.command.run({ ...RUN, command: 'router', args: 'check' })
  expect(text).toContain('inherit -> as asked (floor)  [repo_fix] shadow  fix the payments migration')
  expect(text).toContain('inherit -> as asked (regressed)  [repo_fix] shadow  fix the lexer test')
  await settled()
})

test('main-session effort auto obeys the gate: a floored fix keeps the session effort, a plain one runs at the measured effort', { options: { mainEffort: 'auto', routing: 'auto' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const steps: unknown[] = []
  LIVE_MOCKS(on, seen, steps, null, null, [FIXES_SU])
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  await $.turn.start({ text: 'Fix the failing test in the parser; run pytest until it passes.', turnId: 't1' })
  await drain($.turn.step({ turnId: 't1', index: 0, model: 'claude-fable-5-1', effort: 'high', messageCount: 1 }))
  expect(steps.at(-1)).toBe('low')                                         // the measured effort of repo_fix
  await $.turn.complete({ answer: 'done', durationMs: 1000, isAborted: false, turnId: 't1', reason: 'answer', usage: { model: 'claude-fable-5-1', input_tokens: 10, output_tokens: 10, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 } })
  await $.turn.start({ text: 'Fix the failing test in the payment migration; run pytest until it passes.', turnId: 't2' })
  await drain($.turn.step({ turnId: 't2', index: 0, model: 'claude-fable-5-1', effort: 'high', messageCount: 1 }))
  expect(steps.at(-1)).toBe('high')                                        // the floor: the session's own effort
  await settled()
})

test('the order of the gate, pinned: a failed routed fix, a floored ask, a regressed family, the step up failing too, and the escalation lapsing', { options: { routing: 'auto' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const clock = { now: NOW }
  const st = { ...STATUS, families: [...STATUS.families, { ...FIXES_SU }] }
  CUSTOM_MOCKS(on, seen, st, clock, [], 'Agent')                           // every Agent call fails
  const last = () => st.families.length - 1
  await escalateRepoFix($, seen)                                           // 1. routed to haiku, failed: repo_fix escalated at rung 1
  const risky = fix('tu-2', 'Fix the failing test in the payments migration; run npm test until it passes.', 'fix the payments migration')
  await $.tool.call(risky); await $.agent.spawn(spawnOf(risky))
  expect(spawnSeen(seen)?.model).toBeUndefined()                           // 2. the floor holds it, step up or not
  st.families[last()] = { ...FIXES_SU, last_check: { sample: '6', successes: '2', verdict: 'REGRESSED' } }
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  const r1 = fix('tu-3', 'Fix the failing test in the lexer; run npm test until it passes.', 'fix the lexer test')
  await $.tool.call(r1); await $.agent.spawn(spawnOf(r1))
  expect(spawnSeen(seen)?.model).toBeUndefined()                           // 3. REGRESSED: as asked, no step up
  st.families[last()] = { ...FIXES_SU }
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  const r2 = fix('tu-4', 'Fix the failing test in the tokenizer; run npm test until it passes.', 'fix the tokenizer test')
  await $.tool.call(r2); await $.agent.spawn(spawnOf(r2))
  expect(spawnSeen(seen)?.model).toBe('sonnet')                            // 4. the check passes again: the standing escalation goes to the step up, which fails
  const r3 = fix('tu-5', 'Fix the failing test in the formatter; run npm test until it passes.', 'fix the formatter test')
  await $.tool.call(r3); await $.agent.spawn(spawnOf(r3))
  expect(spawnSeen(seen)?.model).toBeUndefined()                           // 5. rung 2: as asked
  clock.now += 31 * 60_000
  const r4 = fix('tu-6', 'Fix the failing test in the printer; run npm test until it passes.', 'fix the printer test')
  await $.tool.call(r4); await $.agent.spawn(spawnOf(r4))
  expect(spawnSeen(seen)?.model).toBe('haiku')                             // 6. half an hour later the escalation has lapsed: routed again
  const { text } = await $.command.run({ ...RUN, command: 'router', args: 'check' })
  expect(text).toContain('[repo_fix] floor  fix the payments migration')
  expect(text).toContain('-> sonnet low (step up)  [repo_fix] escalated  fix the tokenizer test')
  expect(text).toContain('-> as asked  [repo_fix] escalated  fix the formatter test')
  await settled()
})
