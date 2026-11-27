import { expect, test } from 'claude-code/testing'
import { STATUS, RUN, CUSTOM_MOCKS, settled, spawnOf, spawnSeen } from './helpers'

const WEB = { name: 'web_research', model: 'haiku', effort: 'low', variant: '', rate: '76/78', cost_per_success: 0.022, can_run: true, why: '', last_check: null }
const BROWSER = { name: 'browser_flow', model: 'haiku', effort: 'low', variant: '', rate: '63/63', cost_per_success: 0.0367, can_run: true, why: '', last_check: null }
const DECIDED = { ...STATUS, families: [...STATUS.families, WEB, BROWSER] }

const call = (id: string, prompt: string, description = 'a task') => ({ tool: 'Agent', tool_use_id: id, description, prompt, subagent_type: 'general-purpose' } as const)

test('a code word anywhere keeps the call off the lookup and browser routes: the CI-build question and the login fix are not routed', { options: { routing: 'auto' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  CUSTOM_MOCKS(on, seen, DECIDED, { now: 1_762_000_000_000 })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  const ci = call('tu-ci', 'What is the cause of the failing build on CI? Fix it, then run npm test and report.', 'fix the CI build')
  await $.tool.call(ci)
  await $.agent.spawn(spawnOf(ci))
  expect(spawnSeen(seen)?.model).toBeUndefined()   // was a fact lookup to haiku: 'what is the' matched before the code words were looked at
  const login = call('tu-login', 'Fix the login bug: navigate to localhost:3000, click sign in, verify the dashboard loads.', 'fix the login')
  await $.tool.call(login)
  await $.agent.spawn(spawnOf(login))
  expect(spawnSeen(seen)?.model).toBeUndefined()   // was a browser flow to haiku on three browser words
  const prefix = call('tu-prefix', 'Research the prefix cache behaviour and write up findings', 'prefix research')
  await $.tool.call(prefix)
  await $.agent.spawn(spawnOf(prefix))
  expect(spawnSeen(seen)?.model).toBeUndefined()   // research_synthesis is not decided in STATUS; 'fix' inside 'prefix' is not a code word
  const { text } = await $.command.run({ ...RUN, command: 'router', args: 'check' })
  expect(text).not.toContain('tu-ci')
  expect(text).not.toContain('[web_research]')
  expect(text).not.toContain('[browser_flow]')
  await settled()
})

test('a project override on code-change applies to a fix with no runner word, the class the ledger gives it', { options: { routing: 'auto' } }, async ($, on) => {
  const seen: Record<string, unknown>[] = []
  const withOverride = { ...STATUS, overrides: { '-': { 'code-change': { model: 'opus', effort: 'low', since: '2026-11-03T10:00Z' } } } }
  CUSTOM_MOCKS(on, seen, withOverride, { now: 1_762_000_000_000 })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ ...RUN, command: 'router', args: 'check' })
  const fix = call('tu-fix', 'Fix the bug in parser.py: the date column is parsed with the wrong offset.', 'fix the parser')
  await $.tool.call(fix)
  await $.agent.spawn(spawnOf(fix))
  expect(spawnSeen(seen)?.model).toBe('opus')
  const { text } = await $.command.run({ ...RUN, command: 'router', args: 'check' })
  expect(text).toContain('general-purpose: inherit -> opus low  [override] auto  fix the parser')
  await settled()
})
