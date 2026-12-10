// Node git wrapper and push-checked. Never prompts: no terminal prompt,
// no credential-manager dialog, 60 s timeout per call.

import { spawnSync } from 'node:child_process'
import { realpathSync } from 'node:fs'
import { scanSecrets } from '../core/lint.ts'
import type { SecretHit } from '../core/lint.ts'

export type GitResult = {
  code: number
  stdout: string
  stderr: string
  /** True when the call was cut off (timeout or spawn failure): its outcome is unknown. */
  isCut?: boolean
}
export type GitBytesResult = { code: number; stdout: Uint8Array; stderr: string }
/** A git call; `bytes` runs one whose output is read as raw bytes (blob contents). */
export type Git = ((args: readonly string[]) => GitResult) & { bytes?: (args: readonly string[]) => GitBytesResult }

export const GIT_TIMEOUT_MS = 60_000

/**
 * Variables that make Git use another repository, work tree, index, object store
 * or ref namespace than the one found from the working folder, or that swap
 * objects or history. They are cleared, so the root check and every later call
 * see the library's own repository.
 */
export const REPO_SELECTION_VARS = [
  'GIT_DIR',
  'GIT_WORK_TREE',
  'GIT_INDEX_FILE',
  'GIT_OBJECT_DIRECTORY',
  'GIT_ALTERNATE_OBJECT_DIRECTORIES',
  'GIT_COMMON_DIR',
  'GIT_NAMESPACE',
  'GIT_PREFIX',
  'GIT_REPLACE_REF_BASE',
  'GIT_GRAFT_FILE',
  'GIT_SHALLOW_FILE',
] as const

/** The child's environment: the caller's, less session secrets and repository selection, with prompts off. */
export const gitEnv = (base: NodeJS.ProcessEnv = process.env): NodeJS.ProcessEnv => {
  const env: NodeJS.ProcessEnv = {}
  const cleared = new Set<string>(REPO_SELECTION_VARS)
  for (const [k, v] of Object.entries(base)) {
    if (/^(CLAUDE|ANTHROPIC|OPENAI|CODEX)_/i.test(k)) continue
    if (cleared.has(k.toUpperCase())) continue // names are case-blind on Windows
    env[k] = v
  }
  env['GIT_NO_REPLACE_OBJECTS'] = '1' // scan and push the commits as stored, never a replacement
  env['LC_ALL'] = 'C' // git's messages in English, so a missing branch is recognised
  env['GIT_TERMINAL_PROMPT'] = '0'
  env['GCM_INTERACTIVE'] = 'never'
  env['GIT_ASKPASS'] = ''
  env['SSH_ASKPASS'] = ''
  return env
}

export const makeGit = (cwd: string): Git => {
  const run = (args: readonly string[], encoding: 'utf8' | 'buffer') =>
    spawnSync('git', [...args], {
      cwd,
      env: gitEnv(),
      timeout: GIT_TIMEOUT_MS,
      encoding,
      stdio: ['ignore', 'pipe', 'pipe'],
      maxBuffer: 256 * 1024 * 1024,
      windowsHide: true,
    })
  const git: Git = args => {
    const r = run(args, 'utf8')
    const isCut = r.error !== undefined
    const out: GitResult = {
      code: typeof r.status === 'number' ? r.status : 124,
      stdout: String(r.stdout ?? ''),
      stderr: String(r.stderr ?? '') + (isCut ? `\n${String(r.error)}` : ''),
    }
    if (isCut) out.isCut = true
    return out
  }
  git.bytes = args => {
    const r = run(args, 'buffer')
    const stdout = r.stdout instanceof Uint8Array ? r.stdout : new Uint8Array(0)
    const stderr = r.stderr instanceof Uint8Array ? new TextDecoder().decode(r.stderr) : String(r.stderr ?? '')
    return { code: typeof r.status === 'number' && r.error === undefined ? r.status : 124, stdout, stderr: stderr + (r.error !== undefined ? `\n${String(r.error)}` : '') }
  }
  return git
}

/**
 * The text of a blob for the secret scan. UTF-8 (with or without BOM) decodes.
 * UTF-16 LE/BE decodes when it has a BOM, or, without one, when NUL bytes show
 * which byte is high; either way only if it has no unpaired surrogate and no
 * control character other than tab, CR and LF. UTF-32 (BOM, or three NULs in
 * every four bytes) and everything else is undecodable: the push is refused.
 */
export const decodeBlob = (bytes: Uint8Array): { encoding: 'utf-8' | 'utf-16le' | 'utf-16be'; text: string } | { encoding: 'undecodable' } => {
  const UNDECODABLE = { encoding: 'undecodable' as const }
  const fatal = (label: string, b: Uint8Array): string | undefined => {
    try {
      return new TextDecoder(label, { fatal: true, ignoreBOM: true }).decode(b)
    } catch {
      return undefined // invalid bytes, or an unpaired surrogate in UTF-16
    }
  }
  // C0 and C1 controls, DEL and the non-characters U+FFFE/U+FFFF; tab, LF and CR are text.
  const isText = (t: string): boolean => !/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f\ufffe\uffff]/.test(t)
  const swap = (b: Uint8Array): Uint8Array => {
    const out = new Uint8Array(b.length)
    for (let k = 0; k + 1 < b.length; k += 2) {
      out[k] = b[k + 1] ?? 0
      out[k + 1] = b[k] ?? 0
    }
    return out
  }
  const utf16 = (b: Uint8Array, encoding: 'utf-16le' | 'utf-16be') => {
    if (b.length % 2 !== 0) return UNDECODABLE
    const text = fatal('utf-16le', encoding === 'utf-16be' ? swap(b) : b)
    return text === undefined || !isText(text) ? UNDECODABLE : { encoding, text }
  }
  // UTF-32: by BOM, or by NULs in bytes 2 and 3 (LE) or 0 and 1 (BE) of every group of four.
  if (bytes.length >= 4 && bytes[0] === 0xff && bytes[1] === 0xfe && bytes[2] === 0 && bytes[3] === 0) return UNDECODABLE
  if (bytes.length >= 4 && bytes[0] === 0 && bytes[1] === 0 && bytes[2] === 0xfe && bytes[3] === 0xff) return UNDECODABLE
  if (bytes.length >= 4 && bytes.length % 4 === 0) {
    let isLe32 = true
    let isBe32 = true
    for (let k = 0; k < bytes.length && (isLe32 || isBe32); k += 4) {
      if (bytes[k + 2] !== 0 || bytes[k + 3] !== 0) isLe32 = false
      if (bytes[k] !== 0 || bytes[k + 1] !== 0) isBe32 = false
    }
    if (isLe32 || isBe32) return UNDECODABLE
  }
  if (bytes[0] === 0xff && bytes[1] === 0xfe) return utf16(bytes.subarray(2), 'utf-16le')
  if (bytes[0] === 0xfe && bytes[1] === 0xff) return utf16(bytes.subarray(2), 'utf-16be')
  let oddNul = 0
  let evenNul = 0
  for (let k = 0; k < bytes.length; k++) if (bytes[k] === 0) k % 2 === 0 ? evenNul++ : oddNul++
  if (oddNul + evenNul === 0) {
    const body = bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf ? bytes.subarray(3) : bytes
    const text = fatal('utf-8', body)
    return text === undefined ? UNDECODABLE : { encoding: 'utf-8', text }
  }
  // No BOM: the high byte of ASCII-range characters is NUL, so most NULs sit at odd
  // offsets in UTF-16LE and at even offsets in UTF-16BE (Hangul and other text mix both).
  if (oddNul > evenNul) return utf16(bytes, 'utf-16le')
  if (evenNul > oddNul) return utf16(bytes, 'utf-16be')
  return UNDECODABLE
}

/** Blobs a commit adds or changes, with their paths (`git diff-tree -z`; gitlinks and deletions left out). */
const changedBlobs = (git: Git, commit: string): Array<{ sha: string; path: string }> | { error: string } => {
  const r = git(['diff-tree', '-r', '-m', '--root', '--no-renames', '--no-commit-id', '-z', commit])
  if (r.code !== 0) return { error: r.stderr.trim() }
  const parts = r.stdout.split('\0')
  const out: Array<{ sha: string; path: string }> = []
  for (let k = 0; k + 1 < parts.length; k += 2) {
    const meta = (parts[k] ?? '').replace(/^:/, '').split(' ')
    const mode = meta[1] ?? ''
    const sha = meta[3] ?? ''
    if (/^0+$/.test(sha) || mode === '160000' || mode === '000000') continue
    out.push({ sha, path: parts[k + 1] ?? '' })
  }
  return out
}

export type PushCheckedResult = {
  ok: boolean
  message: string
  /** The commit pushed (equal to the commit scanned) when ok. */
  pushedSha?: string
  /** The base the range was scanned from; undefined when the branch did not exist. */
  base?: string
  scannedCommits: number
}

export type PushCheckedHooks = {
  /** Test seam: runs after the fetch and before the push. */
  afterFetch?: () => void
}

/**
 * The text of one commit that a push would carry: its whole message and its added lines.
 * Reads `git show --format=%B --unified=0` output: the message runs to the first
 * `diff --git`; each file's header (`---`, `+++`, `index`, modes) runs to its first `@@`;
 * inside a hunk every `+` line is added text, even one whose own text starts with `++`.
 */
export const addedText = (show: string, start: 'message' | 'header' = 'message'): string => {
  const out: string[] = []
  let state: 'message' | 'header' | 'hunk' = start
  for (const l of show.split('\n')) {
    if (l.startsWith('diff --git ')) {
      state = 'header'
      continue
    }
    if (state === 'message') {
      out.push(l)
      continue
    }
    if (l.startsWith('@@')) {
      state = 'hunk'
      continue
    }
    if (state === 'hunk' && l.startsWith('+')) out.push(l.slice(1))
  }
  return out.join('\n')
}

const fail = (message: string, scannedCommits = 0, base?: string): PushCheckedResult =>
  base === undefined ? { ok: false, message, scannedCommits } : { ok: false, message, scannedCommits, base }

/** One spelling of a folder for comparison: its real path, case-folded on Windows. */
export const samePathKey = (p: string, platform: NodeJS.Platform = process.platform): string => {
  const real = realpathSync.native(p)
  if (platform !== 'win32') return real.length > 1 ? real.replace(/\/+$/, '') : real
  const r = real.replace(/\\/g, '/')
  return (/^[A-Za-z]:\/$/.test(r) ? r : r.replace(/\/+$/, '')).toLowerCase()
}

/**
 * Refuses unless `dir` is the top of its own work tree. Without this, Git
 * discovers a parent repository for a library kept in a subfolder, and a push
 * would carry the parent's history.
 */
export const checkRepoTop = (git: Git, dir: string): string | undefined => {
  const top = git(['rev-parse', '--show-toplevel'])
  if (top.code !== 0) return `${dir} is not inside a Git work tree: ${top.stderr.trim()}`
  const found = top.stdout.trim()
  let same: boolean
  try {
    same = samePathKey(found) === samePathKey(dir)
  } catch (err) {
    return `cannot compare ${dir} with its repository top ${found}: ${err instanceof Error ? err.message : String(err)}`
  }
  if (!same) return `${dir} is not the top of its repository (the top is ${found}); give the library's own repository folder`
  return undefined
}

/**
 * The one destination for a remote: a configured remote's single push URL, or
 * the URL or path as given. Refuses a remote with more than one push URL, since
 * the base is fetched from one place and the push would reach several.
 */
export const destinationOf = (git: Git, remote: string): { url: string } | { error: string } => {
  const names = git(['remote'])
  if (names.code !== 0) return { error: `cannot list remotes: ${names.stderr.trim()}` }
  if (!names.stdout.split('\n').map(n => n.trim()).includes(remote)) return { url: remote }
  const urls = git(['remote', 'get-url', '--push', '--all', remote])
  if (urls.code !== 0) return { error: `cannot read the push URL of ${remote}: ${urls.stderr.trim()}` }
  const list = urls.stdout.split('\n').map(u => u.trim()).filter(u => u !== '')
  if (list.length !== 1) return { error: `the remote ${remote} has ${list.length} push URLs; give one URL` }
  return { url: list[0] ?? '' }
}

/** Git's words for a connection that broke mid-push: the remote may or may not have the update. */
export const LOST_CONNECTION = /remote end hung up|early EOF|RPC failed|connection (?:reset|closed|timed out)|broken pipe|timed out|ETIMEDOUT|ECONNRESET/i

export const pushChecked = (git: Git, remoteArg: string, branch: string, hooks: PushCheckedHooks = {}): PushCheckedResult => {
  if (!/^[A-Za-z0-9._\/-]+$/.test(branch) || branch.startsWith('-')) return fail(`bad branch name: ${branch}`)
  if (remoteArg.startsWith('-')) return fail(`bad remote: ${remoteArg}`)
  const dest = destinationOf(git, remoteArg)
  if ('error' in dest) return fail(`${dest.error}; nothing pushed`)
  const remote = dest.url
  if (remote.startsWith('-')) return fail(`bad remote URL: ${remote}`)
  const head = git(['rev-parse', '--verify', 'HEAD^{commit}'])
  if (head.code !== 0) return fail(`no HEAD commit: ${head.stderr.trim()}`)
  const sha = head.stdout.trim()

  // 1. Fetch the branch from the destination URL itself.
  const ref = `refs/heads/${branch}`
  const fetched = git(['fetch', '--no-tags', '--quiet', remote, ref])
  let base: string | undefined
  if (fetched.code === 0) {
    const fh = git(['rev-parse', '--verify', 'FETCH_HEAD^{commit}'])
    if (fh.code !== 0) return fail(`cannot read FETCH_HEAD: ${fh.stderr.trim()}`)
    base = fh.stdout.trim()
  } else if (/couldn't find remote ref/i.test(fetched.stderr)) {
    base = undefined
  } else {
    return fail(`fetch failed: ${fetched.stderr.trim()}`)
  }

  // 2. The base must be an ancestor of what is pushed.
  if (base !== undefined) {
    const anc = git(['merge-base', '--is-ancestor', base, sha])
    if (anc.code === 1) return fail('the remote branch is not an ancestor of HEAD: rebase first', 0, base)
    if (anc.code !== 0) return fail(`merge-base failed: ${anc.stderr.trim()}`, 0, base)
  }

  // 3. Scan every commit in base..sha, or all of sha's history when the branch is new.
  const list = git(['rev-list', base === undefined ? sha : `${base}..${sha}`])
  if (list.code !== 0) return fail(`rev-list failed: ${list.stderr.trim()}`, 0, base)
  const commits = list.stdout.split('\n').map(s => s.trim()).filter(s => s !== '')
  const hits: Array<{ commit: string; hit: SecretHit }> = []
  const seenBlobs = new Set<string>()
  for (const c of commits) {
    // The whole message on its own: a `diff --git` line inside it cannot end it early.
    const message = git(['log', '-1', '--no-color', '--format=%B', c])
    if (message.code !== 0) return fail(`cannot read commit ${c}: ${message.stderr.trim()}`, 0, base)
    for (const hit of scanSecrets(message.stdout)) hits.push({ commit: c, hit })
    // Then the patch alone. log.showRoot=true: a root commit's diff is shown whatever the config says.
    const show = git(['-c', 'log.showRoot=true', 'show', '--no-color', '--no-ext-diff', '--no-textconv', '--text', '--unified=0', '--format=', c])
    if (show.code !== 0) return fail(`cannot read commit ${c}: ${show.stderr.trim()}`, 0, base)
    for (const hit of scanSecrets(addedText(show.stdout, 'header'))) hits.push({ commit: c, hit })
    // The patch is read as UTF-8; a UTF-16 file shows there as noise. Read each new
    // blob's bytes: scan UTF-16 by its decoded text, refuse what cannot be decoded.
    const blobs = changedBlobs(git, c)
    if ('error' in blobs) return fail(`cannot list the files of commit ${c}: ${blobs.error}`, 0, base)
    for (const b of blobs) {
      if (seenBlobs.has(b.sha)) continue
      seenBlobs.add(b.sha)
      if (git.bytes === undefined) return fail('cannot read file contents to scan them; nothing pushed', 0, base)
      const raw = git.bytes(['cat-file', 'blob', b.sha])
      if (raw.code !== 0) return fail(`cannot read ${b.path} in commit ${c}: ${raw.stderr.trim()}`, 0, base)
      const decoded = decodeBlob(raw.stdout)
      if (decoded.encoding === 'undecodable') {
        return fail(`${b.path} in commit ${c.slice(0, 12)} is binary or in an encoding the scan cannot read; nothing pushed`, commits.length, base)
      }
      if (decoded.encoding !== 'utf-8') for (const hit of scanSecrets(decoded.text)) hits.push({ commit: c, hit })
    }
  }
  if (hits.length > 0) {
    const lines = hits.map(h => `${h.commit.slice(0, 12)}: ${h.hit.class}`)
    return fail(`secret-like text in outgoing history; nothing pushed\n${[...new Set(lines)].join('\n')}`, commits.length, base)
  }

  hooks.afterFetch?.()

  // 4. Push exactly the scanned sha, leased on the scanned base. --no-follow-tags:
  //    push.followTags=true would otherwise carry annotated tags the scan never read.
  //    --recurse-submodules=no: push.recurseSubmodules would otherwise push submodule
  //    commits the scan never read.
  const lease = `--force-with-lease=${ref}:${base ?? ''}`
  const pushed = git(['push', '--porcelain', '--no-follow-tags', '--recurse-submodules=no', lease, remote, `${sha}:${ref}`])
  if (pushed.code !== 0) {
    const detail = (pushed.stdout + pushed.stderr).trim()
    if (pushed.isCut === true || LOST_CONNECTION.test(detail)) {
      return fail(`push outcome unknown (timeout or lost connection); check the remote\n${detail}`, commits.length, base)
    }
    return fail(`push refused (the remote moved, or the lease failed); nothing pushed\n${detail}`, commits.length, base)
  }
  const result: PushCheckedResult = { ok: true, message: `pushed ${sha} to ${ref} after scanning ${commits.length} commit(s)`, pushedSha: sha, scannedCommits: commits.length }
  if (base !== undefined) result.base = base
  return result
}
