import { expect, test } from 'claude-code/testing'
import { STATUS, RUN, CUSTOM_MOCKS, settled, LIVE_MOCKS, EXPLORE, spawnOf, spawnSeen, nextSpawn, USAGE, drain } from './helpers'

const PRICES = {
  'claude-opus-5': { in: 5, out: 25, read: 0.5, write_5m: 6.25, write_1h: 10 },
  'claude-opus-5-5': { in: 4, out: 20, read: 0.2, write_5m: 5, write_1h: 8 },
  'claude-haiku-5-5': { in: 0.1, out: 0.5, read: 0.01, write_5m: 0.125, write_1h: 0.2 },
}

test('the monitor prices an agent on claude-opus-5 at the catalog rate for that id, not at the opus tier table', { options: { routing: 'auto' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  CUSTOM_MOCKS(on, seen, { ...STATUS, catalog: { ...STATUS.catalog, prices: PRICES } }, { now: 1_762_000_000_000 })
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('ui.close', () => ({ value: undefined }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  const v = await $.agent.spawn({ tool_use_id: 'tp1', prompt: 'Review the design of the parser module.', description: 'review the parser', subagentType: 'general-purpose', provider: { plugin: 'engine', tier: 'core' }, background: false, fork: false, parentModel: 'claude-opus-5', model: 'claude-opus-5' })
  await $.turn.complete({ answer: 'done', durationMs: 1000, isAborted: false, turnId: 'tp1', reason: 'answer', agentId: v.agentId, usage: { model: 'claude-opus-5', input_tokens: 1_000_000, output_tokens: 0, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 } })
  const { text } = await $.command.run({ ...RUN, command: 'router', args: 'monitor' })
  expect(text).toContain('1 done ($5.00)')
  await settled()
})

test("the pane's routed count is the status line's: an escalated call is not a routing", { options: { routing: 'auto' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const steps: unknown[] = []
  LIVE_MOCKS(on, seen, steps, 'Agent')
  on('agent.spawn', (_, e) => { seen.push({ tool: '$spawn', ...e }); return { model: e.model ?? 'claude-fable-5-1', agentId: `a${nextSpawn()}` } })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  await $.turn.start({ text: 'find where the config loader is', turnId: 't1' })
  await $.tool.call(EXPLORE)
  await $.agent.spawn(spawnOf(EXPLORE))
  expect(spawnSeen(seen)?.model).toBe('haiku')
  const again = { ...EXPLORE, tool_use_id: 'tu-explore-2', description: 'find the schema loader' }
  await $.tool.call(again)
  await $.agent.spawn(spawnOf(again))
  await $.turn.complete({ answer: 'done', durationMs: 1000, isAborted: false, turnId: 't1', reason: 'answer', usage: USAGE })
  const { text } = await $.command.run({ ...RUN, command: 'router', args: 'check' })
  expect(text).toContain('routed this session: 1 routed, 0 kept, 1 escalated')
  expect(text).toContain('2 calls · 1 routed')
  await settled()
})

test('the advise estimate is what the turn would have saved on the output it produced at the session effort', async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const steps: unknown[] = []
  LIVE_MOCKS(on, seen, steps, null)
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  await $.turn.start({ text: 'What is the default value of shared_buffers in PostgreSQL 17?', turnId: 't1' })
  await drain($.turn.step({ turnId: 't1', index: 0, model: 'claude-sonnet-5-5', effort: 'xhigh', messageCount: 1 }))
  await $.turn.complete({ answer: 'done', durationMs: 1000, isAborted: false, turnId: 't1', reason: 'answer', usage: { model: 'claude-sonnet-5-5', input_tokens: 0, output_tokens: 1_000_000, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 } })
  const { text } = await $.command.run({ ...RUN, command: 'router', args: 'check' })
  expect(text).toContain('would run at low (est $2.91 less)')   // $10 of output at xhigh; the same work at low is 1/1.41 of it, so $2.91 less, not $4.10
  await settled()
})

test('/router routing or effort with a word that is not a mode says the modes and clears nothing', async ($, on) => {
  const seen: Record<string, unknown>[] = []
  CUSTOM_MOCKS(on, seen, STATUS, { now: 1_762_000_000_000 })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  const r = (await $.command.run({ ...RUN, command: 'router', args: 'routing banana' })).text
  expect(r).toContain('routing ask|auto|shadow|off')
  expect(r).not.toContain('cleared')
  const e = (await $.command.run({ ...RUN, command: 'router', args: 'effort banana' })).text
  expect(e).toContain('effort advise|auto|off')
  await settled()
})
