// The one entry point the hooks module and the runner both call.

import { tokenize } from './grammar.ts'
import { libraryBusy, loadIndex, resolveCalls } from './resolve.ts'
import type { IndexCache } from './resolve.ts'
import { buildEntry, canonicalCall, checkLimits, expandHash } from './entries.ts'
import type { Fs, Sha256 } from './ports.ts'

/** Whose path rules apply: the operating system the engine runs on. */
export type PathRules = 'windows' | 'posix'

/**
 * The path rules of an engine platform as `$.session.info()` names it, or
 * undefined when the platform is not known (then no path counts as absolute).
 */
export const pathRulesOf = (platform: string | undefined): PathRules | undefined =>
  platform === 'windows' ? 'windows' : platform === 'macos' || platform === 'linux' || platform === 'wsl' ? 'posix' : undefined

/** The environment values a library path may name. */
export type PathEnv = {
  /** `HOME`: what `~` means under POSIX rules. */
  home?: string | undefined
  /** `USERPROFILE`: what `~` means under Windows rules, and what `%USERPROFILE%` means always. */
  userProfile?: string | undefined
}

/**
 * Expands a leading `~` (HOME under POSIX rules, USERPROFILE under Windows
 * rules) and `%USERPROFILE%` (USERPROFILE) in the configured library path, and
 * drops trailing separators; a root (`/`, `C:/`) keeps its separator. Under
 * Windows rules backslashes become forward slashes; under POSIX rules a
 * backslash is an ordinary file-name character and is kept.
 */
export const resolveLibraryPath = (raw: string, env: PathEnv, rules: PathRules | undefined): string => {
  const isWindows = rules === 'windows'
  const slashes = (s: string): string => (isWindows ? s.replace(/\\/g, '/') : s)
  // Trailing separators go; a root keeps one (`/`, `C:/`).
  const trim = (s: string): string => (isWindows && /^[A-Za-z]:\/+$/.test(s) ? `${s.slice(0, 2)}/` : s.replace(/(.)\/+$/, '$1'))
  const given = (v: string | undefined): string | undefined => (v === undefined || v === '' ? undefined : trim(slashes(v)))
  const home = given(isWindows ? env.userProfile : env.home)
  const profile = given(env.userProfile)
  let p = raw.trim()
  if (home !== undefined) {
    if (p === '~') p = home
    else if (p.startsWith('~/') || (isWindows && p.startsWith('~\\'))) p = home + p.slice(1)
  }
  if (profile !== undefined) p = p.replace(/%USERPROFILE%/gi, () => profile)
  return trim(slashes(p))
}

/**
 * True when `p` is an absolute local path under the host's rules. Windows: a
 * drive path (`C:/x`, `C:\x`); a UNC path (the file API refuses it) and a
 * drive-relative `/x` or `C:x` are not. POSIX: a path that starts with `/`.
 * Unknown rules: nothing is absolute, so the library is refused.
 */
export const isAbsolutePath = (p: string, rules: PathRules | undefined): boolean => {
  if (rules === 'windows') return /^[A-Za-z]:[\\/]/.test(p)
  if (rules === 'posix') return p.startsWith('/')
  return false
}

export type ExpandDeps = {
  fs: Fs
  sha256: Sha256
  /** The library root, absolute. */
  root: string
  cache?: IndexCache
  scope?: string
}

export type ExpandResult =
  | { kind: 'pass'; warnings: string[] }
  | { kind: 'expand'; entries: string[]; receipts: string[]; hash: string; warnings: string[] }
  | { kind: 'drop'; reason: string; warnings: string[] }

export const expandPrompt = async (
  text: string,
  existingContext: readonly string[] | undefined,
  deps: ExpandDeps,
): Promise<ExpandResult> => {
  const tokens = tokenize(text)
  if (tokens.length === 0) return { kind: 'pass', warnings: [] }
  const warnings: string[] = []
  const busy = await libraryBusy(deps.fs, deps.root)
  if (busy !== undefined) return { kind: 'drop', reason: busy, warnings }
  const index = await loadIndex(deps.fs, deps.root, deps.sha256, deps.cache)
  if (!index.exists) warnings.push(`no task library at ${deps.root}`)
  const res = resolveCalls(tokens, index)
  warnings.push(...res.warnings)
  if (res.drop !== undefined) {
    const reason = index.exists ? res.drop : `no task library at ${deps.root}; ${res.drop}`
    return { kind: 'drop', reason, warnings }
  }
  if (res.calls.length === 0) return { kind: 'pass', warnings }

  const seen = new Set<string>()
  const entries: string[] = []
  const receipts: string[] = []
  const scope = deps.scope ?? 'tasklib'
  for (const call of res.calls) {
    const invokedAs = canonicalCall(call.task.name, call.token.args)
    const key = `${call.task.name}\u0000${call.entry.sha256}\u0000${invokedAs}`
    if (seen.has(key)) continue
    seen.add(key)
    const entry = buildEntry({ task: call.task, sha256: call.entry.sha256, invokedAs, absPath: call.entry.path, scope })
    entries.push(entry)
    receipts.push(
      `tasknames: ${invokedAs} scope=${scope} rev=${call.task.rev} sha256=${call.entry.sha256.slice(0, 8)} chars=${entry.length} ${call.entry.path}`,
    )
  }
  const limits = checkLimits(existingContext, entries)
  if (!limits.ok) return { kind: 'drop', reason: limits.reason, warnings }
  return { kind: 'expand', entries, receipts, hash: await expandHash(entries, deps.sha256), warnings }
}
