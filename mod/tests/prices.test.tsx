import { expect, test } from 'claude-code/testing'
import { STATUS, RUN, CUSTOM_MOCKS, settled } from './helpers'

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
  const v = await $.agent.spawn({ tool_use_id: 'tp1', prompt: 'Review the design of the parser module.', description: 'review the parser', subagentType: 'general-purpose', provider: { kind: 'model' }, parentModel: 'claude-opus-5', model: 'claude-opus-5' })
  await $.turn.complete({ answer: 'done', durationMs: 1000, isAborted: false, turnId: 'tp1', reason: 'answer', agentId: v.agentId, usage: { model: 'claude-opus-5', input_tokens: 1_000_000, output_tokens: 0, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 } })
  const { text } = await $.command.run({ ...RUN, command: 'router', args: 'monitor' })
  expect(text).toContain('1 done ($5.00)')
  await settled()
})
