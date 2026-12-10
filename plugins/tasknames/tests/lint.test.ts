// One run-time fixture per secret class fails /task lint; a clean library passes.

import { expect, test } from 'claude-code/testing'
import { scanSecrets } from '../core/lint.ts'
import { commandArgs, serveFixtures, startSession } from './helpers.ts'
import { DAILY_NOTE, WEEKLY_REVIEW, SECRET_CLASS_OF, TIDY_DESK, assignmentVectors, secretFixtures, simpleTask, taskWithSecret } from './vectors.ts'

const LIB = 'C:/fixture/lintlib'
const A = { options: { libraryPath: LIB } }
const clean = {
  [`${LIB}/daily_note.task.md`]: DAILY_NOTE,
  [`${LIB}/tidy_desk.task.md`]: TIDY_DESK,
  [`${LIB}/weekly_review.task.md`]: WEEKLY_REVIEW,
}

test('a clean library passes /task lint', A, async ($, on) => {
  serveFixtures(on, clean)
  await startSession($)
  const r = await $.command.run(commandArgs('lint'))
  expect(r.text?.startsWith('tasknames lint: 3 task file(s)'), r.text).toBe(true)
  expect(r.text?.includes('no errors'), r.text).toBe(true)
  expect(r.text?.includes('warning: weekly_review.task.md: declares params'), r.text).toBe(true)
})

test('each secret class fails /task lint', A, async ($, on) => {
  const fixtures = secretFixtures()
  const files: Record<string, string> = { ...clean }
  for (const [key, line] of Object.entries(fixtures)) {
    const name = `leak_${key.replace(/-/g, '_')}`
    files[`${LIB}/${name}.task.md`] = taskWithSecret(name, line)
  }
  serveFixtures(on, files)
  await startSession($)
  const r = await $.command.run(commandArgs('lint'))
  expect(r.text?.includes('errors found'), r.text).toBe(true)
  for (const key of Object.keys(fixtures)) {
    const name = `leak_${key.replace(/-/g, '_')}`
    expect(r.text?.includes(`error: ${name}.task.md: secret-like text (${SECRET_CLASS_OF[key]})`), `${key}\n${r.text}`).toBe(true)
  }
  for (const line of Object.values(fixtures)) expect(r.text?.includes(line)).toBe(false)
})

test('scanSecrets reports each class and nothing on clean text', () => {
  for (const [key, line] of Object.entries(secretFixtures())) {
    expect(scanSecrets(`ok line\n${line}\n`).map(h => h.class), key).toContain(SECRET_CLASS_OF[key])
  }
  expect(scanSecrets(DAILY_NOTE)).toEqual([])
  expect(scanSecrets(WEEKLY_REVIEW)).toEqual([])
  expect(scanSecrets('token: ""')).toEqual([])
  expect(scanSecrets('"token": "",')).toEqual([])
})

test('the usual spellings of a secret assignment are hits', () => {
  for (const line of assignmentVectors()) {
    expect(scanSecrets(`ok\n${line}\n`).map(h => h.class), line.slice(0, 6)).toContain('assignment')
  }
})

test('lint: case collisions, reserved names, name mismatch, aliases, conflicts', A, async ($, on) => {
  serveFixtures(on, {
    [`${LIB}/daily_note.task.md`]: DAILY_NOTE,
    [`${LIB}/Daily_Note.task.md`]: DAILY_NOTE,
    [`${LIB}/con.task.md`]: simpleTask('con', 'Body.'),
    [`${LIB}/other.task.md`]: simpleTask('different', 'Body.'),
    [`${LIB}/aliased.task.md`]: simpleTask('aliased', 'Body.', ['aliases: al']),
    [`${LIB}/torn.task.md`]: simpleTask('torn', '<<<<<<< HEAD\na\n=======\nb\n>>>>>>> x'),
  })
  await startSession($)
  const t = (await $.command.run(commandArgs('lint'))).text ?? ''
  expect(t.includes('collides with'), t).toBe(true)
  expect(t.includes('con.task.md: uses a Windows reserved name'), t).toBe(true)
  expect(t.includes('other.task.md: declares name "different"'), t).toBe(true)
  expect(t.includes('aliased.task.md: aliases: update tasknames'), t).toBe(true)
  expect(t.includes('torn.task.md: holds conflict markers'), t).toBe(true)
})

test('lint: a missing library is an error', { options: { libraryPath: 'C:/nowhere' } }, async ($, on) => {
  serveFixtures(on, {})
  await startSession($)
  const t = (await $.command.run(commandArgs('lint'))).text ?? ''
  expect(t.includes('no library folder at C:/nowhere'), t).toBe(true)
})
