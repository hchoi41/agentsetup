// The prompt hook end to end.

import { expect, test } from 'claude-code/testing'
import { commandArgs, promptFrom, serveFixtures, startSession } from './helpers.ts'
import {
  DAILY_NOTE,
  DAILY_NOTE_CRLF_BOM,
  DAILY_NOTE_SHA256,
  GOLDEN_CALL,
  GOLDEN_HASH,
  WEEKLY_REVIEW,
  TIDY_DESK,
  simpleTask,
} from './vectors.ts'
import { expandHash, hashedPart } from '../core/entries.ts'
import { webSha256 } from '../core/ports.ts'

const LIB = 'C:/fixture/libA'
const LIB_B = 'D:/elsewhere/other_root'
const lib = (root: string, extra: Record<string, string> = {}) => ({
  [`${root}/daily_note.task.md`]: DAILY_NOTE,
  [`${root}/tidy_desk.task.md`]: TIDY_DESK,
  [`${root}/weekly_review.task.md`]: WEEKLY_REVIEW,
  ...extra,
})
const A = { options: { libraryPath: LIB } }

const contextOf = (r: unknown): readonly string[] => (r as { context?: readonly string[] }).context ?? []
const dropOf = (r: unknown): string | undefined => (r as { drop?: string }).drop

test('no context: the entry is appended and the visible text is unchanged', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  const text = `please ${GOLDEN_CALL} now`
  const r = await $.prompt.submit(promptFrom('composer', text))
  expect(dropOf(r)).toBeUndefined()
  expect(s.submitted.length).toBe(1)
  expect(s.submitted[0]?.text).toBe(text)
  const ctx = s.submitted[0]?.context ?? []
  expect(ctx.length).toBe(1)
  expect(ctx[0]?.startsWith('<tasknames:task name="daily_note" rev="2"')).toBe(true)
  expect(ctx[0]?.includes(`sha256="${DAILY_NOTE_SHA256}"`)).toBe(true)
  expect(s.logs.some(l => l.includes('::daily_note()') && l.includes('969304c9') && l.includes(`${LIB}/daily_note.task.md`))).toBe(true)
})

test('existing context is kept and the entry goes after it', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  await $.prompt.submit(promptFrom('composer', '::daily_note', ['earlier block']))
  const ctx = s.submitted[0]?.context ?? []
  expect(ctx.length).toBe(2)
  expect(ctx[0]).toBe('earlier block')
  expect(ctx[1]?.includes('name="daily_note"')).toBe(true)
  expect(s.submitted[0]?.text).toBe('::daily_note')
})

test('a prompt without a call passes untouched', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  await $.prompt.submit(promptFrom('composer', 'just words'))
  expect(s.submitted[0]?.context).toBeUndefined()
})

test('existing context near 200,000 characters: drop with the reason', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  const r = await $.prompt.submit(promptFrom('composer', '::daily_note()', ['x'.repeat(199_900)]))
  expect(dropOf(r)?.includes('200000 limit')).toBe(true)
  expect(s.submitted.length).toBe(0)
  expect(s.fills).toEqual(['::daily_note()'])
})

test('new entries over 20,000 characters: drop', A, async ($, on) => {
  const big = simpleTask('big_task', 'word '.repeat(4_100))
  const s = serveFixtures(on, lib(LIB, { [`${LIB}/big_task.task.md`]: big }))
  const r = await $.prompt.submit(promptFrom('composer', '::big_task()'))
  expect(dropOf(r)?.includes('20000 limit')).toBe(true)
  expect(s.submitted.length).toBe(0)
})

test('composer and bridge expand; peer does not', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  await $.prompt.submit(promptFrom('composer', '::daily_note()'))
  await $.prompt.submit(promptFrom('bridge', '::daily_note()'))
  await $.prompt.submit(promptFrom('peer', '::daily_note()'))
  await $.prompt.submit(promptFrom('sdk', '::daily_note()'))
  expect(s.submitted.map(x => contextOf(x).length)).toEqual([1, 1, 0, 0])
  expect(s.logs.filter(l => l.includes('prompt is not expanded')).length).toBe(2)
})

test('extraOrigins ["sdk"] adds sdk', { options: { libraryPath: LIB, extraOrigins: ['sdk'] } }, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  await $.prompt.submit(promptFrom('sdk', '::daily_note()'))
  await $.prompt.submit(promptFrom('peer', '::daily_note()'))
  expect(s.submitted.map(x => contextOf(x).length)).toEqual([1, 0])
})

test('std::vector, fences, inline code and \\:: stay untouched', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  const texts = [
    'use std::vector in C++',
    '```\n::daily_note()\n```\nok',
    'inline `::daily_note()` here',
    'escaped \\::daily_note() here',
  ]
  for (const t of texts) {
    const r = await $.prompt.submit(promptFrom('composer', t))
    expect(dropOf(r)).toBeUndefined()
  }
  expect(s.submitted.map(x => x.text)).toEqual(texts)
  expect(s.submitted.every(x => x.context === undefined)).toBe(true)
})

test('::close(fd) after "(" is dropped and the message shows the bypass', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  const r = await $.prompt.submit(promptFrom('composer', 'call (::close(fd)) first'))
  const reason = dropOf(r) ?? ''
  expect(reason.includes('unknown task ::close')).toBe(true)
  expect(reason.includes('code fence')).toBe(true)
  expect(reason.includes('\\::close')).toBe(true)
  expect(s.submitted.length).toBe(0)
})

test('a near-miss name is dropped with "did you mean"; a far unknown bare name passes', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  const r = await $.prompt.submit(promptFrom('composer', '::daily_nte'))
  expect(dropOf(r)?.includes('did you mean ::daily_note?')).toBe(true)
  const r2 = await $.prompt.submit(promptFrom('composer', 'see ::zebra'))
  expect(dropOf(r2)).toBeUndefined()
  expect(s.logs.some(l => l.includes('::zebra is not a task'))).toBe(true)
})

test('a conflicted task file is refused', A, async ($, on) => {
  const conflicted = DAILY_NOTE.replace('Plain text only.', '<<<<<<< HEAD\nPlain text only.\n=======\nMarkdown.\n>>>>>>> other')
  serveFixtures(on, lib(LIB, { [`${LIB}/daily_note.task.md`]: conflicted }))
  const r = await $.prompt.submit(promptFrom('composer', '::daily_note()'))
  expect(dropOf(r)?.includes('conflict markers')).toBe(true)
})

test('MERGE_HEAD in the library refuses every call', A, async ($, on) => {
  serveFixtures(on, lib(LIB, { [`${LIB}/.git/MERGE_HEAD`]: 'abc\n' }))
  const r = await $.prompt.submit(promptFrom('composer', '::daily_note()'))
  expect(dropOf(r)?.includes('merge or rebase')).toBe(true)
})

test('a rebase-merge folder refuses every call', A, async ($, on) => {
  serveFixtures(on, lib(LIB), [`${LIB}/.git/rebase-merge`])
  const r = await $.prompt.submit(promptFrom('composer', '::daily_note()'))
  expect(dropOf(r)?.includes('rebase-merge')).toBe(true)
})

test('"update tasknames" refusals', A, async ($, on) => {
  serveFixtures(
    on,
    lib(LIB, {
      [`${LIB}/slot_body.task.md`]: simpleTask('slot_body', 'Use {{arg:x}} here.'),
      [`${LIB}/parent_task.task.md`]: simpleTask('parent_task', 'First run ::daily_note() then stop.'),
      [`${LIB}/aliased.task.md`]: simpleTask('aliased', 'Body.', ['aliases: al']),
      [`${LIB}/future.task.md`]: simpleTask('future', 'Body.').replace('format: 1', 'format: 2'),
    }),
  )
  const cases: Array<[string, string]> = [
    ['::daily_note(x=1)', 'calls with arguments'],
    ['::weekly_review()', 'task declares params'],
    ['::slot_body()', 'holds {{arg:}}'],
    ['::parent_task()', 'calls another task'],
    ['::aliased()', 'declares aliases'],
    ['::future()', 'format 2'],
  ]
  for (const [text, why] of cases) {
    const reason = dropOf(await $.prompt.submit(promptFrom('composer', text))) ?? ''
    expect(reason.includes(why), `${text}: ${reason}`).toBe(true)
    expect(reason.includes('update tasknames'), `${text}: ${reason}`).toBe(true)
  }
})

test('/task expand prints the golden expand hash', A, async ($, on) => {
  const both = { ...lib(LIB), ...lib(LIB_B) }
  const s = serveFixtures(on, both)
  await startSession($)
  void s
  const a = await $.command.run({ ...commandArgs(`expand "${GOLDEN_CALL}"`) })
  expect(a.text?.includes(`expand-hash: ${GOLDEN_HASH}`), a.text).toBe(true)
})

test('root A and root B give the golden hash through the prompt hook', { options: { libraryPath: LIB_B } }, async ($, on) => {
  const s = serveFixtures(on, { ...lib(LIB), ...lib(LIB_B) })
  await $.prompt.submit(promptFrom('composer', GOLDEN_CALL))
  const ctx = s.submitted[0]?.context ?? []
  expect(ctx[0]?.endsWith(`path: ${LIB_B}/daily_note.task.md`)).toBe(true)
  expect(await expandHash(ctx, webSha256)).toBe(GOLDEN_HASH)
})

test('root A through the prompt hook gives the golden hash', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  await $.prompt.submit(promptFrom('composer', GOLDEN_CALL))
  expect(await expandHash(s.submitted[0]?.context ?? [], webSha256)).toBe(GOLDEN_HASH)
})

test('a CRLF+BOM twin gives the same expand hash as the LF file', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB, { [`${LIB}/daily_note.task.md`]: DAILY_NOTE_CRLF_BOM }))
  await $.prompt.submit(promptFrom('composer', GOLDEN_CALL))
  const ctx = s.submitted[0]?.context ?? []
  expect(ctx[0]?.includes(`sha256="${DAILY_NOTE_SHA256}"`)).toBe(true)
  expect(await expandHash(ctx, webSha256)).toBe(GOLDEN_HASH)
})

test('entry text ends with the path: line, which the hash leaves out', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  await $.prompt.submit(promptFrom('composer', '::daily_note() and ::tidy_desk() and ::daily_note'))
  const ctx = s.submitted[0]?.context ?? []
  expect(ctx.length).toBe(2)
  for (const entry of ctx) {
    const lines = entry.split('\n')
    expect(lines[lines.length - 1]?.startsWith('path: ')).toBe(true)
    expect(entry.includes('</tasknames:task>')).toBe(false)
    expect(hashedPart(entry).split('\n').some(l => l.startsWith('path: '))).toBe(false)
    expect(entry.includes('\r')).toBe(false)
  }
  const moved = ctx.map(e => e.replace(/path: .*$/, 'path: Z:/somewhere/else.task.md'))
  expect(await expandHash(moved, webSha256)).toBe(await expandHash(ctx, webSha256))
})

test('where: names the library and the runner', A, async ($, on) => {
  serveFixtures(on, lib(LIB))
  await startSession($)
  const r = await $.command.run(commandArgs('where'))
  expect(r.text?.includes(`library: ${LIB}`)).toBe(true)
  expect(r.text?.includes('/runner/runner.ts')).toBe(true)
})

test('list and show read the library', A, async ($, on) => {
  serveFixtures(on, lib(LIB))
  await startSession($)
  const list = await $.command.run(commandArgs('list'))
  expect(list.text?.includes('::daily_note  rev 2')).toBe(true)
  expect(list.text?.includes('::weekly_review  rev 3')).toBe(true)
  const show = await $.command.run(commandArgs('show daily_note'))
  expect(show.text?.includes('Group them by topic.')).toBe(true)
})

test('a missing library gives one notice; a bare unknown name passes', { options: { libraryPath: 'C:/nowhere' } }, async ($, on) => {
  const s = serveFixtures(on, {})
  await $.prompt.submit(promptFrom('composer', 'see ::zebra'))
  await $.prompt.submit(promptFrom('composer', 'see ::zebra'))
  expect(s.logs.filter(l => l.includes('no task library')).length).toBe(1)
  expect(s.submitted.length).toBe(2)
})

test('~ in libraryPath expands through USERPROFILE', { options: { libraryPath: '~/tasklib' } }, async ($, on) => {
  serveFixtures(on, { 'C:/Users/someone/tasklib/daily_note.task.md': DAILY_NOTE })
  await startSession($)
  const r = await $.command.run(commandArgs('where'))
  expect(r.text?.includes('library: C:/Users/someone/tasklib')).toBe(true)
})

test('a tab-indented call inside a fenced list item sends no task context', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  const text = ['- steps:', '  ```', '\t::daily_note()', '  ```'].join('\n')
  const r = await $.prompt.submit(promptFrom('composer', text))
  expect(dropOf(r)).toBeUndefined()
  expect(s.submitted.length).toBe(1)
  expect(s.submitted[0]?.text).toBe(text)
  expect(s.submitted[0]?.context ?? []).toEqual([])
})

test('a call inside an inline example after an escaped backtick sends no task context', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  const text = 'type \\` to get a tick, then write `run ::daily_note() now` in the prompt'
  const r = await $.prompt.submit(promptFrom('composer', text))
  expect(dropOf(r)).toBeUndefined()
  expect(s.submitted.length).toBe(1)
  expect(s.submitted[0]?.context ?? []).toEqual([])
})

test('a call six spaces in, inside a fence of a quoted "-<tab>" list item, sends no task context', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  const text = [' > -\t~~~', '>      ::daily_note()', '> ~~~'].join('\n')
  const r = await $.prompt.submit(promptFrom('composer', text))
  expect(dropOf(r)).toBeUndefined()
  expect(s.submitted.length).toBe(1)
  expect(s.submitted[0]?.context ?? []).toEqual([])
})

test('a quoted fence closed by ">\\t~~~" leaves the next call live: it expands', A, async ($, on) => {
  const s = serveFixtures(on, lib(LIB))
  const text = ['> ~~~', '> code', '>\t~~~', `> ${GOLDEN_CALL}`].join('\n')
  await $.prompt.submit(promptFrom('composer', text))
  expect(s.submitted.length).toBe(1)
  const ctx = s.submitted[0]?.context ?? []
  expect(ctx.length).toBe(1)
  expect(ctx[0]?.startsWith('<tasknames:task name="daily_note"')).toBe(true)
})
