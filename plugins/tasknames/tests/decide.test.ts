// The fault path. `decide` is pure; the hook's .catch calls it.

import { expect, test } from 'claude-code/testing'
import type { On } from 'claude-code'
import { decide, FAULT_REASON, holdsCallToken, readExtraOrigins } from '../core/decide.ts'
import { promptFrom, serveFixtures } from './helpers.ts'
import { DAILY_NOTE } from './vectors.ts'

const composer = { kind: 'composer' }
const throwing = (): never => {
  throw new Error('tokenizer fault')
}

test('decide on composer ::x under a fault drops', () => {
  expect(decide({ text: 'run ::x', origin: composer }, false, [])).toEqual({ action: 'drop', reason: FAULT_REASON })
})

test('peer and task-notification with ::x( pass to next', () => {
  expect(decide({ text: '::x(', origin: { kind: 'peer' } }, false, [])).toEqual({ action: 'next' })
  expect(decide({ text: '::x(', origin: { kind: 'task-notification' } }, false, [])).toEqual({ action: 'next' })
})

test('no :: passes; std::vector under fault passes', () => {
  expect(decide({ text: 'plain words', origin: composer }, false, [])).toEqual({ action: 'next' })
  expect(decide({ text: 'std::vector<int>', origin: composer }, false, [])).toEqual({ action: 'next' })
})

test('next.called passes; meta and commands pass', () => {
  expect(decide({ text: '::x', origin: composer }, true, [])).toEqual({ action: 'next' })
  expect(decide({ text: '::x', origin: composer, isMeta: true }, false, [])).toEqual({ action: 'next' })
  expect(decide({ text: '::x', origin: composer, command: { name: 'review', args: '' } }, false, [])).toEqual({ action: 'next' })
})

test('a bad extraOrigins value is treated as empty', () => {
  for (const bad of ['sdk', 7, null, undefined, { sdk: true }, ['sdk', 3]]) {
    expect(readExtraOrigins(bad)).toEqual([])
    expect(decide({ text: '::x', origin: { kind: 'sdk' } }, false, bad)).toEqual({ action: 'next' })
  }
  expect(decide({ text: '::x', origin: { kind: 'sdk' } }, false, ['sdk'])).toEqual({ action: 'drop', reason: FAULT_REASON })
})

test('the plain "::" fallback runs only when the tokenizer throws', () => {
  expect(holdsCallToken('std::vector', throwing)).toBe(true)
  expect(holdsCallToken('std::vector')).toBe(false)
  expect(decide({ text: 'std::vector', origin: composer }, false, [], throwing)).toEqual({ action: 'drop', reason: FAULT_REASON })
})

const LIB = 'C:/fixture/broken'

/** A library whose folder stats as a directory but cannot be listed: the hook throws. */
function brokenLibrary(on: On): { submitted: string[]; fills: string[] } {
  const out = { submitted: [] as string[], fills: [] as string[] }
  on('fs.stat', (_$, e) =>
    e.path.replace(/\\/g, '/') === LIB ? { value: { kind: 'dir', size: 0, mtimeMs: 0, isLink: false } } : { deny: 'missing' },
  )
  on('session.info', () => ({ value: { transcriptPath: 'C:/fixture/transcript.jsonl', platform: 'windows' as const } }))
  on('fs.exists', () => ({ value: false }))
  on('fs.list', () => ({ deny: 'listing failed' }))
  on('ui.log', () => ({ value: undefined }))
  on('prompt.fill', (_$, e) => {
    out.fills.push(e.text)
    return { isFilled: true, text: e.text, cursor: e.text.length }
  })
  on('prompt.submit', (_$, e) => {
    out.submitted.push(e.text)
    return { text: e.text, context: e.context }
  })
  return out
}

test('a hook fault on a composer call drops the prompt and restores the draft', { options: { libraryPath: LIB } }, async ($, on) => {
  const s = brokenLibrary(on)
  const r = await $.prompt.submit(promptFrom('composer', 'run ::daily_note now'))
  const drop = (r as { drop?: string }).drop ?? ''
  expect(drop.startsWith('tasknames: the task expansion failed ('), drop).toBe(true)
  expect(drop.includes('listing failed'), drop).toBe(true)
  expect(drop.endsWith('; prompt not sent'), drop).toBe(true)
  expect(s.submitted.length).toBe(0)
  expect(s.fills).toEqual(['run ::daily_note now'])
})

// The fault is a refused env.get, which `~/tasklib` needs: std::vector reaches the
// hook (it holds "::") and meets the fault, yet goes through; a composer call is dropped.
test('under a refused env.get, std::vector goes through and a composer call drops', { options: { libraryPath: '~/tasklib' } }, async ($, on) => {
  const s = serveFixtures(on, { 'C:/Users/someone/tasklib/daily_note.task.md': DAILY_NOTE }, [], { env: true })
  await $.prompt.submit(promptFrom('composer', 'std::vector'))
  await $.prompt.submit(promptFrom('peer', '::daily_note('))
  expect(s.submitted.map(x => x.text)).toEqual(['std::vector', '::daily_note('])
  const r = await $.prompt.submit(promptFrom('composer', 'run ::daily_note now'))
  const drop = (r as { drop?: string }).drop ?? ''
  expect(drop.startsWith('tasknames: the task expansion failed ('), drop).toBe(true)
  expect(s.submitted.length).toBe(2)
  expect(s.fills).toEqual(['run ::daily_note now'])
})
