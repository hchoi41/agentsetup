// The library path under the host's path rules, the inspection commands' display-only
// answers, and the one slash-command name this mod answers.

import { expect, test } from 'claude-code/testing'
import { commandArgs, promptFrom, serveFixtures, startSession } from './helpers.ts'
import { DAILY_NOTE, GOLDEN_CALL } from './vectors.ts'
import { isAbsolutePath, pathRulesOf, resolveLibraryPath } from '../core/expand.ts'

const dropOf = (r: unknown): string => (r as { drop?: string }).drop ?? ''

test('path rules: a local drive path is absolute on Windows only (UNC refused); /x on POSIX only', () => {
  expect(isAbsolutePath('C:/tasklib', 'windows')).toBe(true)
  expect(isAbsolutePath('C:\\tasklib', 'windows')).toBe(true)
  expect(isAbsolutePath('//server/share/tasklib', 'windows')).toBe(false)
  expect(isAbsolutePath('\\\\server\\share', 'windows')).toBe(false)
  expect(isAbsolutePath('/tasklib', 'windows')).toBe(false)
  expect(isAbsolutePath('C:tasklib', 'windows')).toBe(false)
  expect(isAbsolutePath('tasklib', 'windows')).toBe(false)
  expect(isAbsolutePath('C:/tasklib', 'posix')).toBe(false)
  expect(isAbsolutePath('C:\\tasklib', 'posix')).toBe(false)
  expect(isAbsolutePath('\\\\server\\share', 'posix')).toBe(false)
  expect(isAbsolutePath('/home/someone/tasklib', 'posix')).toBe(true)
  expect(isAbsolutePath('/tasklib', undefined)).toBe(false)
  expect(pathRulesOf('windows')).toBe('windows')
  expect(pathRulesOf('macos')).toBe('posix')
  expect(pathRulesOf('linux')).toBe('posix')
  expect(pathRulesOf('wsl')).toBe('posix')
  expect(pathRulesOf('unknown')).toBeUndefined()
  expect(pathRulesOf(undefined)).toBeUndefined()
})

test('path normalisation keeps drive and POSIX roots and POSIX backslashes', () => {
  expect(resolveLibraryPath('C:/', {}, 'windows')).toBe('C:/')
  expect(resolveLibraryPath('C:\\', {}, 'windows')).toBe('C:/')
  expect(resolveLibraryPath('C://', {}, 'windows')).toBe('C:/')
  expect(resolveLibraryPath('C:\\tasklib\\', {}, 'windows')).toBe('C:/tasklib')
  expect(resolveLibraryPath('~', { userProfile: 'C:\\', home: '/ignored' }, 'windows')).toBe('C:/')
  expect(resolveLibraryPath('~\\tasklib', { userProfile: 'C:\\Users\\someone\\' }, 'windows')).toBe('C:/Users/someone/tasklib')
  expect(resolveLibraryPath('/', {}, 'posix')).toBe('/')
  expect(resolveLibraryPath('/srv/tasklib//', {}, 'posix')).toBe('/srv/tasklib')
  expect(resolveLibraryPath('/srv/a\\b', {}, 'posix')).toBe('/srv/a\\b')
  expect(resolveLibraryPath('~/tasklib', { home: '/home/someone/', userProfile: 'C:\\Users\\x' }, 'posix')).toBe('/home/someone/tasklib')
  // ~ is HOME on POSIX and USERPROFILE on Windows; %USERPROFILE% is USERPROFILE on both
  expect(resolveLibraryPath('~/tasklib', { userProfile: '/profile' }, 'posix')).toBe('~/tasklib')
  expect(resolveLibraryPath('~/tasklib', { home: '/home/someone' }, 'windows')).toBe('~/tasklib')
  expect(resolveLibraryPath('%USERPROFILE%/tasklib', { home: '/home/someone', userProfile: '/profile' }, 'posix')).toBe('/profile/tasklib')
  expect(resolveLibraryPath('%userprofile%\\tasklib', { userProfile: 'D:\\me' }, 'windows')).toBe('D:/me/tasklib')
})

for (const platform of ['linux', 'macos', 'wsl'] as const) {
  test(`on ${platform} a C:/ libraryPath is refused as relative`, { options: { libraryPath: 'C:/tasklib' } }, async ($, on) => {
    const s = serveFixtures(on, { 'C:/tasklib/daily_note.task.md': DAILY_NOTE }, [], { platform })
    const drop = dropOf(await $.prompt.submit(promptFrom('composer', GOLDEN_CALL)))
    expect(drop.includes('not an absolute local path'), drop).toBe(true)
    expect(s.submitted.length).toBe(0)
  })
}

test('on Linux a /home path and ~ through HOME are read', { options: { libraryPath: '~/tasklib' } }, async ($, on) => {
  // On a Windows test machine the kit resolves `/home/...` against its drive before the
  // fs hooks see it, so the fixture is served at both spellings; the mod's root stays POSIX.
  const file = '/home/someone/tasklib/daily_note.task.md'
  const s = serveFixtures(on, { [file]: DAILY_NOTE, [`C:${file}`]: DAILY_NOTE }, [], {
    platform: 'linux',
    envValues: { HOME: '/home/someone' },
  })
  const r = await $.prompt.submit(promptFrom('composer', GOLDEN_CALL))
  expect(s.submitted.length, `${dropOf(r)} ${s.logs.join(' | ')}`).toBe(1)
  expect(s.submitted[0]?.context?.[0]?.includes('path: /home/someone/tasklib/daily_note.task.md')).toBe(true)
})

test('on Windows a drive root is kept as C:/', { options: { libraryPath: 'C:\\' } }, async ($, on) => {
  serveFixtures(on, { 'C:/daily_note.task.md': DAILY_NOTE })
  await startSession($)
  const w = (await $.command.run(commandArgs('where'))).text ?? ''
  expect(w.includes('library: C:/\n'), w).toBe(true)
})

test('on Windows a drive-relative /tasklib is refused', { options: { libraryPath: '/tasklib' } }, async ($, on) => {
  const s = serveFixtures(on, { '/tasklib/daily_note.task.md': DAILY_NOTE })
  const drop = dropOf(await $.prompt.submit(promptFrom('composer', GOLDEN_CALL)))
  expect(drop.includes('not an absolute local path'), drop).toBe(true)
  expect(s.submitted.length).toBe(0)
})

for (const platform of ['unknown', null] as const) {
  test(`a platform that is ${platform === null ? 'refused' : platform} refuses the library; a call drops`, { options: { libraryPath: 'C:/tasklib' } }, async ($, on) => {
    const s = serveFixtures(on, { 'C:/tasklib/daily_note.task.md': DAILY_NOTE }, [], { platform })
    const drop = dropOf(await $.prompt.submit(promptFrom('composer', GOLDEN_CALL)))
    expect(drop.includes('platform'), drop).toBe(true)
    expect(s.submitted.length).toBe(0)
  })
}

test('every /task answer is display-only: show and expand reach no request', { options: { libraryPath: 'C:/tasklib' } }, async ($, on) => {
  serveFixtures(on, { 'C:/tasklib/daily_note.task.md': DAILY_NOTE })
  await startSession($)
  for (const args of ['show daily_note', `expand "${GOLDEN_CALL}"`, 'list', 'where', 'lint', 'nonsense', 'show nope']) {
    const r = await $.command.run(commandArgs(args))
    expect(r.isTextDisplayOnly, args).toBe(true)
  }
  const show = await $.command.run(commandArgs('show daily_note'))
  expect(show.text?.startsWith('C:/tasklib/daily_note.task.md'), show.text).toBe(true)
})

test('with /task registered, /tn is passed on to whoever else serves it', { options: { libraryPath: 'C:/tasklib' } }, async ($, on) => {
  on('command.run', { command: 'tn' }, () => ({ text: 'another mod answered /tn' }))
  const s = serveFixtures(on, { 'C:/tasklib/daily_note.task.md': DAILY_NOTE })
  await startSession($)
  expect(s.registered).toEqual(['task'])
  const tn = await $.command.run({ ...commandArgs('where'), command: 'tn' })
  expect(tn.text).toBe('another mod answered /tn')
  const task = await $.command.run(commandArgs('where'))
  expect(task.text?.startsWith('tasknames 0.1.0'), task.text).toBe(true)
})

test('with /tn registered, /task is passed on to whoever else serves it', { options: { libraryPath: 'C:/tasklib' } }, async ($, on) => {
  on('command.run', { command: 'task' }, () => ({ text: 'the other /task answered' }))
  serveFixtures(on, { 'C:/tasklib/daily_note.task.md': DAILY_NOTE }, [], { takenNames: ['task'] })
  await startSession($)
  const task = await $.command.run(commandArgs('where'))
  expect(task.text).toBe('the other /task answered')
  const tn = await $.command.run({ ...commandArgs('where'), command: 'tn' })
  expect(tn.text?.startsWith('tasknames 0.1.0'), tn.text).toBe(true)
})

test('before any registration, neither /task nor /tn is answered by this mod', { options: { libraryPath: 'C:/tasklib' } }, async ($, on) => {
  on('command.run', () => ({ text: 'not this mod' }))
  serveFixtures(on, { 'C:/tasklib/daily_note.task.md': DAILY_NOTE })
  for (const command of ['task', 'tn']) {
    const r = await $.command.run({ ...commandArgs('where'), command })
    expect(r.text, command).toBe('not this mod')
  }
})

const other = (name: string) => ({ name, description: 'another command', source: 'plugin' as const, plugin: 'someone-else' })

test('a /task another mod already holds is not replaced: /tn is registered instead', { options: { libraryPath: 'C:/tasklib' } }, async ($, on) => {
  on('command.run', { command: 'task' }, () => ({ text: 'the other /task answered' }))
  const s = serveFixtures(on, { 'C:/tasklib/daily_note.task.md': DAILY_NOTE }, [], { listed: [other('task')] })
  await startSession($)
  expect(s.registered).toEqual(['tn'])
  expect((await $.command.run(commandArgs('where'))).text).toBe('the other /task answered')
  const tn = await $.command.run({ ...commandArgs('where'), command: 'tn' })
  expect(tn.text?.startsWith('tasknames 0.1.0'), tn.text).toBe(true)
})

test('when /task and /tn are both held (any case), neither is registered and a notice says so', { options: { libraryPath: 'C:/tasklib' } }, async ($, on) => {
  const s = serveFixtures(on, { 'C:/tasklib/daily_note.task.md': DAILY_NOTE }, [], {
    listed: [other('Task'), { name: 'tn', description: 'a user command', source: 'user' }],
  })
  await startSession($)
  expect(s.registered).toEqual([])
  expect(s.logs.some(l => l.includes('/task and /tn are both taken')), s.logs.join(' | ')).toBe(true)
  // ::name calls still expand
  await $.prompt.submit(promptFrom('composer', GOLDEN_CALL))
  expect(s.submitted.length).toBe(1)
})

test('a /task this plugin registered earlier does not block it', { options: { libraryPath: 'C:/tasklib' } }, async ($, on) => {
  const s = serveFixtures(on, { 'C:/tasklib/daily_note.task.md': DAILY_NOTE }, [], {
    listed: [{ name: 'task', description: 'ours', source: 'plugin', plugin: 'tasknames' }],
  })
  await startSession($)
  expect(s.registered).toEqual(['task'])
})

test('an unreadable command list registers nothing', { options: { libraryPath: 'C:/tasklib' } }, async ($, on) => {
  const s = serveFixtures(on, { 'C:/tasklib/daily_note.task.md': DAILY_NOTE }, [], { listed: null })
  await startSession($)
  expect(s.registered).toEqual([])
  expect(s.logs.some(l => l.includes('command list could not be read')), s.logs.join(' | ')).toBe(true)
})

test('on Windows a UNC libraryPath is refused as not a local drive path', { options: { libraryPath: '\\\\server\\share\\tasklib' } }, async ($, on) => {
  const s = serveFixtures(on, { '//server/share/tasklib/daily_note.task.md': DAILY_NOTE })
  const drop = dropOf(await $.prompt.submit(promptFrom('composer', GOLDEN_CALL)))
  expect(drop.includes('not an absolute local path'), drop).toBe(true)
  expect(s.submitted.length).toBe(0)
})
