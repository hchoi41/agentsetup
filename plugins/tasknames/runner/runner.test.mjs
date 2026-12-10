// Runner tests: node --test "runner/*.test.mjs"
// Real git, local repositories only (a bare repo in a temp folder); no network.

import { test, after } from 'node:test'
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { deflateSync } from 'node:zlib'
import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { DAILY_NOTE, GOLDEN_CALL, GOLDEN_HASH, WEEKLY_REVIEW, TIDY_DESK, assignmentVectors, secretFixtures, taskWithSecret } from '../tests/vectors.ts'
import { isMissingError } from '../core/ports.ts'
import { LOST_CONNECTION, REPO_SELECTION_VARS, addedText, checkRepoTop, decodeBlob, gitEnv, makeGit, pushChecked } from './git.ts'
import { rootOf } from './paths.ts'
import { expandPrompt, resolveLibraryPath } from '../core/expand.ts'
import { webSha256 } from '../core/ports.ts'

const HERE = dirname(fileURLToPath(import.meta.url))
const RUNNER = join(HERE, 'runner.ts')
const TMP = mkdtempSync(join(tmpdir(), 'tasknames-runner-'))
after(() => rmSync(TMP, { recursive: true, force: true }))

let counter = 0
const fresh = name => {
  const d = join(TMP, `${name}-${++counter}`)
  mkdirSync(d, { recursive: true })
  return d
}

const IDENT = ['-c', 'user.name=Fixture', '-c', 'user.email=fixture' + '@' + 'example.invalid']

const git = (cwd, ...args) => {
  const r = spawnSync('git', [...IDENT, ...args], { cwd, env: gitEnv(), encoding: 'utf8', timeout: 60_000, stdio: ['ignore', 'pipe', 'pipe'] })
  if (r.status !== 0) throw new Error(`git ${args.join(' ')} failed: ${r.stderr}`)
  return r.stdout.trim()
}

const runner = (...args) =>
  spawnSync(process.execPath, [RUNNER, ...args], { encoding: 'utf8', timeout: 120_000, stdio: ['ignore', 'pipe', 'pipe'] })

const hashOf = out => /expand-hash: ([0-9a-f]{64})/.exec(out)?.[1]

/** A bare repo plus a working clone with one commit holding the fixture library. */
const seeded = (files = { 'daily_note.task.md': DAILY_NOTE, 'tidy_desk.task.md': TIDY_DESK }) => {
  const bare = fresh('bare')
  git(bare, 'init', '--bare', '-q', '-b', 'main')
  const work = fresh('seed')
  git(work, 'init', '-q', '-b', 'main')
  for (const [f, text] of Object.entries(files)) writeFileSync(join(work, f), text)
  writeFileSync(join(work, '.gitattributes'), '*.task.md text eol=lf\n')
  git(work, 'add', '-A')
  git(work, 'commit', '-q', '-m', 'seed')
  git(work, 'push', '-q', bare, 'main:refs/heads/main')
  return { bare, work }
}

const commitFile = (repo, file, text, msg) => {
  writeFileSync(join(repo, file), text)
  git(repo, 'add', '-A')
  git(repo, 'commit', '-q', '-m', msg)
  return git(repo, 'rev-parse', 'HEAD')
}

const remoteSha = (bare, branch) => {
  const r = spawnSync('git', ['rev-parse', '--verify', '-q', `refs/heads/${branch}`], { cwd: bare, env: gitEnv(), encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] })
  return r.status === 0 ? r.stdout.trim() : undefined
}

test('runner expand gives the golden hash, the same as the prompt hook', () => {
  const lib = fresh('golden_lib')
  writeFileSync(join(lib, 'daily_note.task.md'), DAILY_NOTE)
  const r = runner('expand', lib, GOLDEN_CALL)
  assert.equal(r.status, 0, r.stderr)
  assert.equal(hashOf(r.stdout), GOLDEN_HASH)
})

test('runner expand refuses a call it cannot bind, exit non-zero', () => {
  const lib = fresh('refuse_lib')
  writeFileSync(join(lib, 'weekly_review.task.md'), WEEKLY_REVIEW)
  const r = runner('expand', lib, '::weekly_review(period=2026-W49)')
  assert.notEqual(r.status, 0)
  assert.match(r.stderr, /update tasknames/)
})

test('two clones of a local bare repo under differently named roots give the same expand hash', () => {
  const { bare } = seeded()
  const a = join(fresh('machine_a'), 'tasklib')
  const b = join(fresh('Other Root With Spaces'), 'lib_copy')
  git(TMP, 'clone', '-q', bare, a)
  git(TMP, 'clone', '-q', bare, b)
  const ra = runner('expand', a, `${GOLDEN_CALL} then ::tidy_desk`)
  const rb = runner('expand', b, `${GOLDEN_CALL} then ::tidy_desk`)
  assert.equal(ra.status, 0, ra.stderr)
  assert.equal(rb.status, 0, rb.stderr)
  assert.ok(hashOf(ra.stdout))
  assert.equal(hashOf(ra.stdout), hashOf(rb.stdout))
  assert.notEqual(ra.stdout, rb.stdout) // the path: lines differ; the hash leaves them out
  const single = runner('expand', a, GOLDEN_CALL)
  assert.equal(hashOf(single.stdout), GOLDEN_HASH)
})

test('a secret added then removed in successive commits is refused; nothing pushed', () => {
  const { bare, work } = seeded()
  const before = remoteSha(bare, 'main')
  const leak = secretFixtures()['github-token']
  commitFile(work, 'leaky.task.md', taskWithSecret('leaky', leak), 'add notes')
  commitFile(work, 'leaky.task.md', taskWithSecret('leaky', 'nothing here'), 'clean notes')
  const r = runner('push-checked', bare, 'main', '--repo', work)
  assert.notEqual(r.status, 0)
  assert.match(r.stderr, /secret-like text/)
  assert.match(r.stderr, /github-token/)
  assert.doesNotMatch(r.stderr, new RegExp(leak))
  assert.equal(remoteSha(bare, 'main'), before)
})

test('the first push to a branch that does not exist scans the full history', () => {
  const { bare, work } = seeded()
  const leak = secretFixtures()['cloud-key']
  commitFile(work, 'old.task.md', taskWithSecret('old', leak), 'old')
  commitFile(work, 'old.task.md', taskWithSecret('old', 'clean'), 'clean')
  // main on the remote is behind; a new branch has no base, so the whole history is scanned
  const res = pushChecked(makeGit(work), bare, 'feature')
  assert.equal(res.ok, false)
  assert.equal(res.base, undefined)
  assert.ok(res.scannedCommits >= 3, `scanned ${res.scannedCommits}`)
  assert.equal(remoteSha(bare, 'feature'), undefined)

  const clean = seeded()
  commitFile(clean.work, 'extra.task.md', taskWithSecret('extra', 'fine'), 'extra')
  const ok = pushChecked(makeGit(clean.work), clean.bare, 'fresh_branch')
  assert.equal(ok.ok, true, ok.message)
  assert.equal(ok.scannedCommits, 2)
  assert.equal(remoteSha(clean.bare, 'fresh_branch'), ok.pushedSha)
})

test('a diverged base is refused with "rebase first"', () => {
  const { bare, work } = seeded()
  const other = join(fresh('other'), 'clone')
  git(TMP, 'clone', '-q', bare, other)
  commitFile(other, 'theirs.task.md', taskWithSecret('theirs', 'theirs'), 'theirs')
  git(other, 'push', '-q', 'origin', 'main')
  const theirs = remoteSha(bare, 'main')
  commitFile(work, 'mine.task.md', taskWithSecret('mine', 'mine'), 'mine')
  const r = runner('push-checked', bare, 'main', '--repo', work)
  assert.notEqual(r.status, 0)
  assert.match(r.stderr, /rebase first/)
  assert.equal(remoteSha(bare, 'main'), theirs)
})

test('the remote moving after the fetch makes the lease fail; nothing of ours is pushed', () => {
  const { bare, work } = seeded()
  const other = join(fresh('racer'), 'clone')
  git(TMP, 'clone', '-q', bare, other)
  commitFile(work, 'mine.task.md', taskWithSecret('mine', 'mine'), 'mine')
  let raced
  const res = pushChecked(makeGit(work), bare, 'main', {
    afterFetch: () => {
      commitFile(other, 'race.task.md', taskWithSecret('race', 'race'), 'race')
      git(other, 'push', '-q', 'origin', 'main')
      raced = remoteSha(bare, 'main')
    },
  })
  assert.equal(res.ok, false)
  assert.match(res.message, /lease|remote moved/)
  assert.equal(remoteSha(bare, 'main'), raced)
})

test('a clean range is pushed and the pushed sha equals the scanned sha', () => {
  const { bare, work } = seeded()
  const head = commitFile(work, 'new_one.task.md', taskWithSecret('new_one', 'plain words'), 'new task')
  const r = runner('push-checked', bare, 'main', '--repo', work)
  assert.equal(r.status, 0, r.stderr)
  assert.match(r.stdout, new RegExp(`pushed ${head}`))
  assert.match(r.stdout, /scanning 1 commit/)
  assert.equal(remoteSha(bare, 'main'), head)
})

test('an unreachable remote exits non-zero', () => {
  const { work } = seeded()
  const r = runner('push-checked', join(TMP, 'no-such-remote.git'), 'main', '--repo', work)
  assert.notEqual(r.status, 0)
  assert.match(r.stderr, /fetch failed/)
})

test('runner lint matches /task lint on the secret fixtures', () => {
  const lib = fresh('lint_lib')
  writeFileSync(join(lib, 'daily_note.task.md'), DAILY_NOTE)
  const fixtures = secretFixtures()
  for (const [key, line] of Object.entries(fixtures)) {
    const name = `leak_${key.replace(/-/g, '_')}`
    writeFileSync(join(lib, `${name}.task.md`), taskWithSecret(name, line))
  }
  const r = runner('lint', lib)
  assert.equal(r.status, 1)
  const classes = { 'private-key': 'private-key', 'github-token': 'github-token', 'cloud-key': 'cloud-key', 'cloud-key-sk': 'cloud-key', 'cloud-key-xox': 'cloud-key', assignment: 'assignment', 'high-entropy': 'high-entropy' }
  for (const key of Object.keys(fixtures)) {
    const name = `leak_${key.replace(/-/g, '_')}`
    assert.match(r.stdout, new RegExp(`error: ${name}\\.task\\.md: secret-like text \\(${classes[key]}\\)`))
  }
  for (const line of Object.values(fixtures)) assert.ok(!r.stdout.includes(line))

  const clean = fresh('lint_clean')
  writeFileSync(join(clean, 'daily_note.task.md'), DAILY_NOTE)
  const ok = runner('lint', clean)
  assert.equal(ok.status, 0, ok.stdout)
  assert.match(ok.stdout, /no errors/)
})

test('a secret in the root commit is scanned even with log.showRoot=false', () => {
  const bare = fresh('bare_root')
  git(bare, 'init', '--bare', '-q', '-b', 'main')
  const work = fresh('root_work')
  git(work, 'init', '-q', '-b', 'main')
  git(work, 'config', 'log.showRoot', 'false')
  const leak = secretFixtures()['github-token']
  commitFile(work, 'notes.task.md', taskWithSecret('notes', leak), 'root')
  commitFile(work, 'notes.task.md', taskWithSecret('notes', 'clean'), 'clean')
  const res = pushChecked(makeGit(work), bare, 'main')
  assert.equal(res.ok, false, res.message)
  assert.match(res.message, /github-token/)
  assert.equal(remoteSha(bare, 'main'), undefined)
})

test('an added line whose text starts with ++, and a message line starting with -, are scanned', () => {
  const leak = secretFixtures()['github-token']
  const { bare, work } = seeded()
  const before = remoteSha(bare, 'main')
  commitFile(work, 'plus.task.md', `++ ${leak}\n`, 'plus line')
  const r1 = pushChecked(makeGit(work), bare, 'main')
  assert.equal(r1.ok, false, r1.message)
  assert.equal(remoteSha(bare, 'main'), before)

  const second = seeded()
  writeFileSync(join(second.work, 'msg.txt'), 'x\n')
  git(second.work, 'add', '-A')
  git(second.work, 'commit', '-q', '-m', 'subject', '-m', `- ${leak}`)
  const r2 = pushChecked(makeGit(second.work), second.bare, 'main')
  assert.equal(r2.ok, false, r2.message)

  // unit: headers before the first @@ are skipped, + lines after it are kept
  const show = ['msg', '- listed', '', 'diff --git a/f b/f', 'index 1..2', '--- a/f', '+++ b/f', '@@ -0,0 +1,2 @@', '+++ two pluses', '+plain', '-removed'].join('\n')
  assert.equal(addedText(show), ['msg', '- listed', '', '++ two pluses', 'plain'].join('\n'))
})

test('the usual spellings of a secret assignment are refused by push-checked', () => {
  const { bare, work } = seeded()
  const before = remoteSha(bare, 'main')
  commitFile(work, 'env.task.md', `${assignmentVectors()[0]}\n`, 'env')
  const r = runner('push-checked', bare, 'main', '--repo', work)
  assert.notEqual(r.status, 0)
  assert.match(r.stderr, /assignment/)
  assert.equal(remoteSha(bare, 'main'), before)
})

test('only ENOENT/ENOTDIR count as missing; a refusal or EACCES is a fault', () => {
  assert.equal(isMissingError(Object.assign(new Error('x'), { code: 'ENOENT' })), true)
  assert.equal(isMissingError(Object.assign(new Error('x'), { code: 'ENOTDIR' })), true)
  assert.equal(isMissingError(new Error('tasknames: $.fs.stat: stat C:/x failed: ENOENT')), true)
  assert.equal(isMissingError(Object.assign(new Error('x'), { code: 'EACCES' })), false)
  assert.equal(isMissingError(new Error('tasknames: $.fs.stat: refused by a rule')), false)
  assert.equal(isMissingError(undefined), false)
  // runner: a library root under a file (ENOTDIR) is "no library", not a crash
  const dir = fresh('notdir')
  const file = join(dir, 'plain.txt')
  writeFileSync(file, 'x')
  const r = runner('expand', join(file, 'lib'), '::daily_note')
  assert.equal(r.status, 0, r.stderr)
  assert.match(r.stderr, /no task library/)
})

test('usage error exits non-zero', () => {
  assert.notEqual(runner('nonsense').status, 0)
})

test('push-checked refuses a library folder that is a subfolder of another repository; nothing fetched or pushed', () => {
  const { bare } = seeded()
  const before = remoteSha(bare, 'main')
  const parent = fresh('parent_repo')
  git(parent, 'init', '-q', '-b', 'main')
  const sub = join(parent, 'tasklib')
  mkdirSync(sub)
  writeFileSync(join(parent, 'parent_only.txt'), 'history of the parent\n')
  writeFileSync(join(sub, 'daily_note.task.md'), DAILY_NOTE)
  git(parent, 'add', '-A')
  git(parent, 'commit', '-q', '-m', 'parent history')
  const r = runner('push-checked', bare, 'main', '--repo', sub)
  assert.notEqual(r.status, 0)
  assert.match(r.stderr, /not the top of its repository/)
  assert.match(r.stderr, /nothing pushed/)
  assert.equal(remoteSha(bare, 'main'), before)
  // checked before any fetch: an unreachable remote gives the same refusal, not "fetch failed"
  const r2 = runner('push-checked', join(TMP, 'no-such-remote.git'), 'main', '--repo', sub)
  assert.notEqual(r2.status, 0)
  assert.match(r2.stderr, /not the top of its repository/)
  assert.doesNotMatch(r2.stderr, /fetch failed/)
  // without --repo, the working folder is checked the same way
  const r3 = spawnSync(process.execPath, [RUNNER, 'push-checked', bare, 'main'], { cwd: sub, encoding: 'utf8', timeout: 120_000, stdio: ['ignore', 'pipe', 'pipe'] })
  assert.notEqual(r3.status, 0)
  assert.match(r3.stderr, /not the top of its repository/)
  assert.equal(remoteSha(bare, 'main'), before)
})

test('push-checked accepts the repository top however its spelling differs', () => {
  const { bare, work } = seeded()
  const head = commitFile(work, 'top.task.md', taskWithSecret('top', 'plain'), 'top')
  assert.equal(checkRepoTop(makeGit(work), work), undefined)
  // a trailing separator, and on Windows another letter case, name the same folder
  const spelled = process.platform === 'win32' ? `${work.toUpperCase()}\\` : `${work}/`
  assert.equal(checkRepoTop(makeGit(spelled), spelled), undefined)
  const r = runner('push-checked', bare, 'main', '--repo', spelled)
  assert.equal(r.status, 0, r.stderr)
  assert.equal(remoteSha(bare, 'main'), head)
})

test('push-checked pushes no tags, even with push.followTags=true and an annotated tag on the pushed commit', () => {
  const { bare, work } = seeded()
  git(work, 'config', 'push.followTags', 'true')
  const head = commitFile(work, 'tagged.task.md', taskWithSecret('tagged', 'plain'), 'tagged')
  git(work, 'tag', '-a', 'v1', '-m', 'an annotated tag the scan never reads')
  const r = runner('push-checked', bare, 'main', '--repo', work)
  assert.equal(r.status, 0, r.stderr)
  assert.equal(remoteSha(bare, 'main'), head)
  const tags = spawnSync('git', ['for-each-ref', 'refs/tags'], { cwd: bare, env: gitEnv(), encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] })
  assert.equal(tags.status, 0, tags.stderr)
  assert.equal(tags.stdout.trim(), '')
})

test('push-checked ignores GIT_DIR and the other repository-selection variables of its caller', () => {
  const { bare, work } = seeded()
  const head = commitFile(work, 'mine.task.md', taskWithSecret('mine', 'plain'), 'mine')
  const other = fresh('other_repo')
  git(other, 'init', '-q', '-b', 'main')
  const otherHead = commitFile(other, 'theirs.txt', 'another repository\n', 'other history')
  const env = { ...process.env, GIT_DIR: join(other, '.git'), GIT_WORK_TREE: other, GIT_INDEX_FILE: join(other, '.git', 'index') }
  const r = spawnSync(process.execPath, [RUNNER, 'push-checked', bare, 'main', '--repo', work], { env, encoding: 'utf8', timeout: 120_000, stdio: ['ignore', 'pipe', 'pipe'] })
  assert.equal(r.status, 0, r.stderr)
  assert.equal(remoteSha(bare, 'main'), head)
  assert.notEqual(remoteSha(bare, 'main'), otherHead)
  // the variables are cleared whatever their case, and replacement objects are off
  const cleaned = gitEnv(Object.fromEntries(REPO_SELECTION_VARS.map(k => [k.toLowerCase(), 'x'])))
  for (const k of REPO_SELECTION_VARS) assert.equal(cleaned[k] ?? cleaned[k.toLowerCase()], undefined, k)
  assert.equal(cleaned.GIT_NO_REPLACE_OBJECTS, '1')
})

test('a secret after a pasted diff --git line in a commit message is still scanned', () => {
  const { bare, work } = seeded()
  const before = remoteSha(bare, 'main')
  const leak = secretFixtures()['github-token']
  writeFileSync(join(work, 'note.txt'), 'x\n')
  git(work, 'add', '-A')
  const message = ['fix the note', '', 'diff --git a/x b/x', '--- a/x', '+++ b/x', '@@ -1 +1 @@', `pasted ${leak}`].join('\n')
  git(work, 'commit', '-q', '-m', message)
  const r = runner('push-checked', bare, 'main', '--repo', work)
  assert.notEqual(r.status, 0)
  assert.match(r.stderr, /github-token/)
  assert.doesNotMatch(r.stderr, new RegExp(leak))
  assert.equal(remoteSha(bare, 'main'), before)
})

test('a replacement object cannot hide a secret commit from the scan', () => {
  const { bare, work } = seeded()
  const before = remoteSha(bare, 'main')
  const parent = git(work, 'rev-parse', 'HEAD')
  const leaky = commitFile(work, 'hidden.task.md', taskWithSecret('hidden', secretFixtures()['github-token']), 'hidden')
  // a clean stand-in with the same parent, swapped in with git replace
  const cleanTree = git(work, 'rev-parse', `${parent}^{tree}`)
  const standIn = git(work, 'commit-tree', cleanTree, '-p', parent, '-m', 'hidden')
  git(work, 'replace', leaky, standIn)
  const r = runner('push-checked', bare, 'main', '--repo', work)
  assert.notEqual(r.status, 0)
  assert.match(r.stderr, /github-token/)
  assert.equal(remoteSha(bare, 'main'), before)
})

test('a named remote with more than one push URL is refused; one push URL is used for fetch and push', () => {
  const { bare, work } = seeded()
  const second = fresh('second_bare')
  git(second, 'init', '--bare', '-q', '-b', 'main')
  const before = remoteSha(bare, 'main')
  commitFile(work, 'both.task.md', taskWithSecret('both', 'plain'), 'both')
  git(work, 'remote', 'add', 'dest', bare)
  git(work, 'remote', 'set-url', '--add', '--push', 'dest', bare)
  git(work, 'remote', 'set-url', '--add', '--push', 'dest', second)
  const r = runner('push-checked', 'dest', 'main', '--repo', work)
  assert.notEqual(r.status, 0)
  assert.match(r.stderr, /2 push URLs/)
  assert.equal(remoteSha(bare, 'main'), before)
  assert.equal(remoteSha(second, 'main'), undefined)
  // one push URL that differs from the fetch URL: the base is fetched from the push URL
  git(work, 'remote', 'set-url', '--delete', '--push', 'dest', bare.replace(/\\/g, '\\\\'))
  const ok = runner('push-checked', 'dest', 'main', '--repo', work)
  assert.equal(ok.status, 0, ok.stderr)
  assert.match(ok.stdout, /scanning 2 commit/) // the new branch on the second remote: its whole history
  assert.equal(remoteSha(second, 'main'), git(work, 'rev-parse', 'HEAD'))
  assert.equal(remoteSha(bare, 'main'), before)
})

test('push-checked does not push submodule commits, even with push.recurseSubmodules=on-demand', () => {
  const subBare = fresh('sub_bare')
  git(subBare, 'init', '--bare', '-q', '-b', 'main')
  const subSeed = fresh('sub_seed')
  git(subSeed, 'init', '-q', '-b', 'main')
  commitFile(subSeed, 'readme.txt', 'sub\n', 'sub seed')
  git(subSeed, 'push', '-q', subBare, 'main:refs/heads/main')
  const subBefore = remoteSha(subBare, 'main')
  const { bare, work } = seeded()
  git(work, '-c', 'protocol.file.allow=always', 'submodule', 'add', '-q', subBare, 'sub')
  git(work, 'commit', '-q', '-m', 'add sub')
  const inner = join(work, 'sub')
  commitFile(inner, 'unscanned.txt', 'never scanned\n', 'sub change')
  git(work, 'add', 'sub')
  git(work, 'commit', '-q', '-m', 'bump sub')
  git(work, 'config', 'push.recurseSubmodules', 'on-demand')
  const r = runner('push-checked', bare, 'main', '--repo', work)
  assert.equal(r.status, 0, r.stderr)
  assert.equal(remoteSha(bare, 'main'), git(work, 'rev-parse', 'HEAD'))
  assert.equal(remoteSha(subBare, 'main'), subBefore)
})

test('a POSIX library path with a backslash names the same files through the hook and the runner', async () => {
  const configured = '/srv/my\\lib/'
  const hookRoot = resolveLibraryPath(configured, {}, 'posix')
  const runnerRoot = rootOf(configured, 'linux', '/anywhere')
  assert.equal(hookRoot, '/srv/my\\lib')
  assert.equal(runnerRoot, hookRoot)
  // the core reads exactly <root>/<file>, backslash kept, through either root
  const file = `${hookRoot}/daily_note.task.md`
  const seen = []
  const fs = {
    readText: async p => (seen.push(p), p === file ? DAILY_NOTE : Promise.reject(new Error(`no ${p}`))),
    stat: async p => (seen.push(p), p === hookRoot ? { kind: 'dir', size: 0, mtimeMs: 0 } : p === file ? { kind: 'file', size: DAILY_NOTE.length, mtimeMs: 1 } : undefined),
    list: async p => (seen.push(p), p === hookRoot ? [{ name: 'daily_note.task.md', kind: 'file' }] : []),
    exists: async p => (seen.push(p), false),
  }
  const r = await expandPrompt(GOLDEN_CALL, [], { fs, sha256: webSha256, root: runnerRoot })
  assert.equal(r.kind, 'expand')
  assert.ok(r.entries[0].endsWith(`path: ${file}`), r.entries[0])
  assert.ok(seen.includes(file))
  assert.ok(seen.every(p => p.startsWith('/srv/my\\lib')), seen.join(' '))
  assert.equal(r.hash, GOLDEN_HASH)
  // on Windows the runner writes forward slashes, as the hook does
  assert.equal(rootOf('C:\\tasks\\lib\\', 'win32', 'D:\\x'), 'C:/tasks/lib')
  assert.equal(resolveLibraryPath('C:\\tasks\\lib\\', {}, 'windows'), 'C:/tasks/lib')
})

/** UTF-16 bytes of `text`, built at run time: little-endian, or big-endian by swapping each pair. */
const utf16 = (text, { bom = true, bigEndian = false } = {}) => {
  const le = Buffer.from((bom ? '\ufeff' : '') + text, 'utf16le')
  if (!bigEndian) return le
  const be = Buffer.alloc(le.length)
  for (let k = 0; k + 1 < le.length; k += 2) {
    be[k] = le[k + 1]
    be[k + 1] = le[k]
  }
  return be
}

test('a credential assignment in a UTF-16 file is found by push-checked (BOM LE, no-BOM LE, BOM BE)', () => {
  const line = assignmentVectors()[0]
  for (const [label, bytes] of [
    ['utf-16le with BOM', utf16(`${line}\r\n`)],
    ['utf-16le without BOM', utf16(`${line}\r\n`, { bom: false })],
    ['utf-16be with BOM', utf16(`${line}\r\n`, { bigEndian: true })],
  ]) {
    const { bare, work } = seeded()
    const before = remoteSha(bare, 'main')
    writeFileSync(join(work, 'settings.txt'), bytes)
    git(work, 'add', '-A')
    git(work, 'commit', '-q', '-m', 'settings')
    const r = runner('push-checked', bare, 'main', '--repo', work)
    assert.notEqual(r.status, 0, label)
    assert.match(r.stderr, /assignment/, label)
    assert.doesNotMatch(r.stderr, new RegExp(line.slice(-8)), label)
    assert.equal(remoteSha(bare, 'main'), before, label)
  }
  // a clean UTF-16 file passes
  const { bare, work } = seeded()
  writeFileSync(join(work, 'notes.txt'), utf16('plain words only\r\n'))
  git(work, 'add', '-A')
  git(work, 'commit', '-q', '-m', 'notes')
  const ok = runner('push-checked', bare, 'main', '--repo', work)
  assert.equal(ok.status, 0, ok.stderr)
})

test('a binary or undecodable file is refused by name; nothing pushed', () => {
  for (const [file, bytes] of [
    ['picture.bin', Buffer.from([0x89, 0x50, 0x00, 0x00, 0x0d, 0x0a, 0x00, 0x1a, 0xff, 0x00])],
    ['latin.txt', Buffer.from([0x63, 0x61, 0x66, 0xe9, 0x0a])],
  ]) {
    const { bare, work } = seeded()
    const before = remoteSha(bare, 'main')
    writeFileSync(join(work, file), bytes)
    git(work, 'add', '-A')
    git(work, 'commit', '-q', '-m', 'blob')
    const r = runner('push-checked', bare, 'main', '--repo', work)
    assert.notEqual(r.status, 0, file)
    assert.match(r.stderr, new RegExp(`${file.replace('.', '\\.')} in commit [0-9a-f]{12} is binary or in an encoding`), r.stderr)
    assert.equal(remoteSha(bare, 'main'), before, file)
  }
  // unit: the encodings the scan reads
  assert.deepEqual(decodeBlob(new Uint8Array([0xef, 0xbb, 0xbf, 0x61])), { encoding: 'utf-8', text: 'a' })
  assert.equal(decodeBlob(utf16('ab')).encoding, 'utf-16le')
  assert.equal(decodeBlob(utf16('ab', { bom: false, bigEndian: true })).encoding, 'utf-16be')
  assert.equal(decodeBlob(utf16('ab', { bom: false, bigEndian: true })).text, 'ab')
  assert.equal(decodeBlob(new Uint8Array([0x61, 0x00, 0x62])).encoding, 'undecodable')
  assert.deepEqual(decodeBlob(new Uint8Array(0)), { encoding: 'utf-8', text: '' })
})

test('a push cut off by a timeout or a lost connection reports an unknown outcome, not "nothing pushed"', () => {
  const { bare, work } = seeded()
  commitFile(work, 'cut.task.md', taskWithSecret('cut', 'plain'), 'cut')
  const real = makeGit(work)
  for (const broken of [
    { code: 124, stdout: '', stderr: 'spawnSync git ETIMEDOUT', isCut: true },
    { code: 128, stdout: '', stderr: 'fatal: the remote end hung up unexpectedly' },
  ]) {
    const g = Object.assign(args => (args[0] === 'push' ? broken : real(args)), { bytes: real.bytes })
    const res = pushChecked(g, bare, 'main')
    assert.equal(res.ok, false)
    assert.match(res.message, /outcome unknown/)
    assert.match(res.message, /check the remote/)
    assert.doesNotMatch(res.message, /nothing pushed/)
  }
  assert.equal(LOST_CONNECTION.test('! [rejected] main -> main (stale info)'), false)
})

/** Pushes one commit holding `file` with `bytes`; answers the runner's result and whether the remote moved. */
const pushOneFile = (file, bytes) => {
  const { bare, work } = seeded()
  const before = remoteSha(bare, 'main')
  writeFileSync(join(work, file), bytes)
  git(work, 'add', '-A')
  git(work, 'commit', '-q', '-m', file)
  const r = runner('push-checked', bare, 'main', '--repo', work)
  return { r, moved: remoteSha(bare, 'main') !== before }
}

test('UTF-32 text and a DEFLATE stream are refused by name, not read as UTF-16', () => {
  const words = 'plain words for the encoding check\n'
  const le32 = Buffer.alloc(words.length * 4)
  for (let k = 0; k < words.length; k++) le32.writeUInt32LE(words.charCodeAt(k), k * 4)
  const be32 = Buffer.alloc(words.length * 4)
  for (let k = 0; k < words.length; k++) be32.writeUInt32BE(words.charCodeAt(k), k * 4)
  const deflated = deflateSync(Buffer.from(words.repeat(40)))
  // NULs only at odd offsets, as UTF-16LE has them, but the low bytes are control codes
  const oddNulControls = Buffer.from([0x01, 0x00, 0x02, 0x00, 0x1b, 0x00, 0x7f, 0x00])
  const cases = [
    ['utf32le.txt', Buffer.concat([Buffer.from([0xff, 0xfe, 0x00, 0x00]), le32])],
    ['utf32le_nobom.txt', le32],
    ['utf32be_nobom.txt', be32],
    ['stream.bin', deflated],
    ['controls.bin', oddNulControls],
  ]
  for (const [file, bytes] of cases) {
    assert.equal(decodeBlob(bytes).encoding, 'undecodable', file)
    const { r, moved } = pushOneFile(file, bytes)
    assert.notEqual(r.status, 0, file)
    assert.match(r.stderr, new RegExp(`${file.replace('.', '\\.')} in commit [0-9a-f]{12} is binary or in an encoding`), r.stderr)
    assert.equal(moved, false, file)
  }
})

test('BOM-less UTF-16 Korean text is accepted and scanned, LE and BE; a credential in it is refused', () => {
  const korean = '\uac00 notes\r\n\ud55c\uae00 \uba54\ubaa8\r\n'
  for (const bigEndian of [false, true]) {
    const label = bigEndian ? 'utf-16be' : 'utf-16le'
    const clean = utf16(korean, { bom: false, bigEndian })
    assert.deepEqual(decodeBlob(clean), { encoding: label, text: korean }, label)
    const ok = pushOneFile('notes.txt', clean)
    assert.equal(ok.r.status, 0, `${label}: ${ok.r.stderr}`)
    assert.equal(ok.moved, true, label)
    const leaky = utf16(`${korean}${assignmentVectors()[0]}\r\n`, { bom: false, bigEndian })
    const bad = pushOneFile('notes.txt', leaky)
    assert.notEqual(bad.r.status, 0, label)
    assert.match(bad.r.stderr, /assignment/, label)
    assert.equal(bad.moved, false, label)
  }
})
