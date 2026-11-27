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
