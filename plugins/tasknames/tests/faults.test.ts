// Refused file-system looks fail closed, a relative library root
// is refused, a dropped bridge prompt leaves the local box alone, unreadable files
// are reported, and the /tn fallback.

import { expect, test } from 'claude-code/testing'
import { commandArgs, promptFrom, serveFixtures, startSession } from './helpers.ts'
import { DAILY_NOTE, TIDY_DESK } from './vectors.ts'

const LIB = 'C:/fixture/faultlib'
const A = { options: { libraryPath: LIB } }
const lib = {
  [`${LIB}/daily_note.task.md`]: DAILY_NOTE,
  [`${LIB}/tidy_desk.task.md`]: TIDY_DESK,
}
const dropOf = (r: unknown): string => (r as { drop?: string }).drop ?? ''

test('MERGE_HEAD present and fs.exists refused: every call drops', A, async ($, on) => {
  const s = serveFixtures(on, { ...lib, [`${LIB}/.git/MERGE_HEAD`]: 'abc\n' }, [], {
    exists: p => p.includes('/.git/'),
  })
  for (const text of ['::daily_note', '::daily_note()']) {
    const drop = dropOf(await $.prompt.submit(promptFrom('composer', text)))
    expect(drop.startsWith('tasknames: the task expansion failed ('), `${text}: ${drop}`).toBe(true)
  }
  expect(s.submitted.length).toBe(0)
})

test('MERGE_HEAD present and fs.exists answered: dropped as a merge', A, async ($, on) => {
  const s = serveFixtures(on, { ...lib, [`${LIB}/.git/MERGE_HEAD`]: 'abc\n' })
  const drop = dropOf(await $.prompt.submit(promptFrom('composer', '::daily_note')))
  expect(drop.includes('merge or rebase'), drop).toBe(true)
  expect(s.submitted.length).toBe(0)
})

test('a listed task file whose stat is refused is refused by name', A, async ($, on) => {
  const s = serveFixtures(on, lib, [], { stat: p => p.endsWith('/daily_note.task.md') })
  for (const text of ['do ::daily_note now', '::daily_note()']) {
    const drop = dropOf(await $.prompt.submit(promptFrom('composer', text)))
    expect(drop.includes('::daily_note: daily_note.task.md: unreadable:'), `${text}: ${drop}`).toBe(true)
    expect(drop.includes('unknown task'), drop).toBe(false)
  }
  expect(s.submitted.length).toBe(0)
  // the other task still expands
  await $.prompt.submit(promptFrom('composer', '::tidy_desk()'))
  expect(s.submitted.length).toBe(1)
})

test('a listed task file whose read is refused is refused by name', A, async ($, on) => {
  const s = serveFixtures(on, lib, [], { read: p => p.endsWith('/daily_note.task.md') })
  const drop = dropOf(await $.prompt.submit(promptFrom('composer', 'do ::daily_note now')))
  expect(drop.includes('::daily_note: daily_note.task.md: unreadable:'), drop).toBe(true)
  expect(s.submitted.length).toBe(0)
})

test('a refused stat of the library root drops the call', A, async ($, on) => {
  const s = serveFixtures(on, lib, [], { stat: p => p === LIB })
  for (const text of ['::daily_note', '::daily_note()']) {
    const drop = dropOf(await $.prompt.submit(promptFrom('composer', text)))
    expect(drop.startsWith('tasknames: the task expansion failed ('), `${text}: ${drop}`).toBe(true)
  }
  await $.prompt.submit(promptFrom('composer', 'std::vector'))
  expect(s.submitted.map(x => x.text)).toEqual(['std::vector'])
})

test('a relative libraryPath is refused, not read under the working folder', { options: { libraryPath: 'tasklib' } }, async ($, on) => {
  const s = serveFixtures(on, { 'tasklib/daily_note.task.md': DAILY_NOTE })
  await startSession($)
  const drop = dropOf(await $.prompt.submit(promptFrom('composer', '::daily_note()')))
  expect(drop.includes('not an absolute local path'), drop).toBe(true)
  expect(s.submitted.length).toBe(0)
  const w = await $.command.run(commandArgs('where'))
  expect(w.text?.includes('not an absolute local path'), w.text).toBe(true)
})

test('on Windows, ~ with no USERPROFILE is refused even when HOME is set', { options: { libraryPath: '~/tasklib' } }, async ($, on) => {
  const s = serveFixtures(on, { '~/tasklib/daily_note.task.md': DAILY_NOTE, '/home/someone/tasklib/daily_note.task.md': DAILY_NOTE }, [], { envValues: { HOME: '/home/someone' } })
  const drop = dropOf(await $.prompt.submit(promptFrom('composer', '::daily_note()')))
  expect(drop.includes('not an absolute local path'), drop).toBe(true)
  expect(s.submitted.length).toBe(0)
})

test('a dropped bridge prompt does not overwrite the local prompt box', A, async ($, on) => {
  const s = serveFixtures(on, lib)
  const drop = dropOf(await $.prompt.submit(promptFrom('bridge', '::nope()')))
  expect(drop.includes('unknown task'), drop).toBe(true)
  expect(s.fills).toEqual([])
  await $.prompt.submit(promptFrom('composer', '::nope()'))
  expect(s.fills).toEqual(['::nope()'])
})

test('with no library the drop reason says so', { options: { libraryPath: 'C:/nowhere' } }, async ($, on) => {
  serveFixtures(on, {})
  for (let k = 0; k < 2; k++) {
    const drop = dropOf(await $.prompt.submit(promptFrom('composer', '::daily_note()')))
    expect(drop.includes('no task library at C:/nowhere'), drop).toBe(true)
  }
})

test('/task lint and /task list report an unreadable file', A, async ($, on) => {
  serveFixtures(on, lib, [], { read: p => p.endsWith('/daily_note.task.md') })
  await startSession($)
  const lint = (await $.command.run(commandArgs('lint'))).text ?? ''
  expect(lint.includes('errors found'), lint).toBe(true)
  expect(lint.includes('error: daily_note.task.md: unreadable:'), lint).toBe(true)
  const list = (await $.command.run(commandArgs('list'))).text ?? ''
  expect(list.includes('::daily_note  (unreadable:'), list).toBe(true)
  expect(list.includes('::tidy_desk  rev 1'), list).toBe(true)
})

test('/task lint under a refused fs.exists reports the cause', A, async ($, on) => {
  serveFixtures(on, lib, [], { exists: () => true })
  await startSession($)
  const lint = (await $.command.run(commandArgs('lint'))).text ?? ''
  expect(lint.startsWith('tasknames: '), lint).toBe(true)
  expect(lint.includes('refused'), lint).toBe(true)
})

test('/tn is registered when /task is refused', A, async ($, on) => {
  const s = serveFixtures(on, lib, [], { takenNames: ['task'] })
  await startSession($)
  expect(s.registered).toEqual(['task', 'tn'])
  const r = await $.command.run({ ...commandArgs('where'), command: 'tn' })
  expect(r.text?.startsWith('tasknames 0.1.0'), r.text).toBe(true)
})
