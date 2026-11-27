import { expect, test } from 'claude-code/testing'
import { STATUS, RUN, CUSTOM_MOCKS, settled, spawnOf, spawnSeen } from './helpers'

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
