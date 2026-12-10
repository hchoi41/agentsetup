// tasknames v0.1 hooks module: wires the pure core to `$`.
// `::name` / `::name()` in a prompt expands into hidden context; `/task` reads the library.

import type { EngineInterface, Register } from 'claude-code'
import { expandPrompt, isAbsolutePath, pathRulesOf, resolveLibraryPath } from '../core/expand.ts'
import type { ExpandResult, PathEnv } from '../core/expand.ts'
import { decide, faultReason, holdsCallToken, isAllowedOrigin } from '../core/decide.ts'
import { tokenize } from '../core/grammar.ts'
import { freeCommandNames } from '../core/commandname.ts'
import type { CommandName } from '../core/commandname.ts'
import { formatLint, lintLibrary } from '../core/lint.ts'
import { loadIndex } from '../core/resolve.ts'
import type { IndexCache } from '../core/resolve.ts'
import { errorText, isMissingError, webSha256 } from '../core/ports.ts'
import type { Fs, FsKind } from '../core/ports.ts'

const VERSION = '0.1.0'
const DESCRIPTION = 'Named tasks: list, show, where, lint, expand "<text>"'
const USAGE = [
  'usage: /task list | show <name> | where | lint | expand "<text>"',
  'Call a task in a prompt with ::name or ::name(). Write \\::name to send it as text.',
].join('\n')

type Dollar = EngineInterface

const kindOf = (k: string): FsKind => (k === 'file' || k === 'dir' ? k : 'other')

/** The `Fs` port over `$.fs`. */
const fsPort = ($: { fs: Dollar['fs'] }): Fs => ({
  readText: async path => {
    const v = await $.fs.read(path)
    return typeof v === 'string' ? v : ''
  },
  stat: async path => {
    try {
      const s = await $.fs.stat(path)
      return { kind: kindOf(s.kind), size: s.size, mtimeMs: s.mtimeMs }
    } catch (err) {
      // Only ENOENT means "missing"; a refusal or any other failure is a fault.
      if (isMissingError(err)) return undefined
      throw err
    }
  },
  list: async path => (await $.fs.list(path)).map(e => ({ name: e.name, kind: kindOf(e.kind) })),
  // A refused look rejects and reaches the caller: never read as "not there".
  exists: async path => $.fs.exists(path),
})

const unquote = (s: string): string => {
  const t = s.trim()
  return t.length >= 2 && t.startsWith('"') && t.endsWith('"') ? t.slice(1, -1).replace(/\\"/g, '"') : t
}

const describeExpand = (r: ExpandResult): string => {
  const warn = r.warnings.map(w => `note: ${w}`)
  if (r.kind === 'pass') return [...warn, 'tasknames: no task call to expand; the prompt would be sent as typed'].join('\n')
  if (r.kind === 'drop') return [...warn, `tasknames: ${r.reason}; prompt not sent`].join('\n')
  return [...warn, ...r.receipts, '', ...r.entries.flatMap(e => [e, '']), `expand-hash: ${r.hash}`].join('\n')
}

type Options = Parameters<Register>[1]

/**
 * The library root from `libraryPath`, `~` and `%USERPROFILE%` expanded through `$.env`.
 * Rejects when the result is not absolute: `$.fs` would read a relative path
 * under the session's working folder, so a project folder could supply tasks.
 */
async function libraryRoot($: Dollar, options: Options): Promise<string> {
  // The host's path rules: `C:/x` is absolute on Windows and relative elsewhere.
  let platform: string | undefined
  try {
    platform = (await $.session.info()).platform
  } catch {
    platform = undefined
  }
  const rules = pathRulesOf(platform)
  if (rules === undefined) {
    throw new Error(`the engine's platform (${platform ?? 'not given'}) is not known, so the library folder cannot be checked as absolute`)
  }
  const configured = options['libraryPath']
  const raw = typeof configured === 'string' && configured !== '' ? configured : '~/tasklib'
  // `~` is HOME on POSIX and USERPROFILE on Windows; `%USERPROFILE%` is USERPROFILE.
  const env: PathEnv = {}
  if ((raw.includes('~') && rules === 'windows') || /%USERPROFILE%/i.test(raw)) env.userProfile = await $.env.get('USERPROFILE')
  if (raw.includes('~') && rules === 'posix') env.home = await $.env.get('HOME')
  const root = resolveLibraryPath(raw, env, rules)
  if (!isAbsolutePath(root, rules)) {
    throw new Error(`the library folder "${root}" is not an absolute local path (set libraryPath to a local drive path on Windows or a /path elsewhere; ~ needs USERPROFILE on Windows, HOME elsewhere)`)
  }
  return root
}

function log($: Dollar, text: string): void {
  try {
    $.ui.log(text)
  } catch {
    // a log line that cannot be shown changes nothing
  }
}

/** Puts a dropped prompt back in the local box: only for a prompt typed there (`composer`). */
function restoreDraft($: Dollar, e: { text: string; origin?: { kind?: unknown } }): void {
  if (e.origin?.kind !== 'composer') return
  try {
    void $.prompt.fill({ text: e.text, mode: 'replace' }).catch(() => undefined)
  } catch {
    // the draft could not be put back; the drop still stands
  }
}

/**
 * Every /task answer is for the person alone (`isTextDisplayOnly`): `show` and
 * `expand` print task bodies and absolute paths, which then go in no request.
 */
async function runTask($: Dollar, args: string, options: Options, cache: IndexCache): Promise<{ text: string; isTextDisplayOnly: true }> {
  try {
    return { ...(await runTaskInner($, args, options, cache)), isTextDisplayOnly: true }
  } catch (err) {
    return { text: `tasknames: ${errorText(err)}`, isTextDisplayOnly: true }
  }
}

async function runTaskInner($: Dollar, args: string, options: Options, cache: IndexCache): Promise<{ text: string }> {
  const trimmed = args.trim()
  const space = trimmed.indexOf(' ')
  const sub = space < 0 ? trimmed : trimmed.slice(0, space)
  const rest = space < 0 ? '' : trimmed.slice(space + 1)
  const root = await libraryRoot($, options)
  const fs = fsPort($)
  if (sub === 'where') {
    const rules = pathRulesOf((await $.session.info()).platform)
    const exists = (await fs.stat(root))?.kind === 'dir'
    return {
      text: [
        `tasknames ${VERSION}`,
        `library: ${root}${exists ? '' : ' (not found)'}`,
        `runner: ${rules === 'windows' ? $.plugin.root.replace(/\\/g, '/') : $.plugin.root}/runner/runner.ts (Node 22.18+ on 22.x, or 23.6+)`,
      ].join('\n'),
    }
  }
  if (sub === 'list') {
    const index = await loadIndex(fs, root, webSha256, cache)
    if (!index.exists) return { text: `tasknames: no task library at ${root}` }
    const rows = [...index.entries.values()].map(en =>
      en.parsed.ok
        ? `::${en.stem}  rev ${en.parsed.task.rev}  ${en.parsed.task.summary}`
        : `::${en.stem}  (${en.isUnreadable === true ? '' : 'unreadable: '}${en.parsed.error})`,
    )
    return { text: rows.length > 0 ? rows.join('\n') : `tasknames: no tasks in ${root}` }
  }
  if (sub === 'show') {
    const name = rest.trim().replace(/^::/, '').replace(/\(\)$/, '')
    const index = await loadIndex(fs, root, webSha256, cache)
    const en = index.entries.get(name)
    if (en === undefined) return { text: `tasknames: no task named ${name} in ${root}` }
    if (en.isUnreadable === true && !en.parsed.ok) return { text: `${en.path}\n(${en.parsed.error})` }
    return { text: `${en.path}\nsha256 ${en.sha256}\n\n${en.text}` }
  }
  if (sub === 'lint') {
    return { text: formatLint(await lintLibrary(fs, root, webSha256)) }
  }
  if (sub === 'expand') {
    const r = await expandPrompt(unquote(rest), [], { fs, sha256: webSha256, root, cache })
    return { text: describeExpand(r) }
  }
  return { text: USAGE }
}

export const register: Register = (on, options) => {
  const cache: IndexCache = new Map()
  const notices = { isMissingShown: false }
  const extraOrigins: unknown = options['extraOrigins']
  const hint = 'list | show <name> | where | lint | expand "<text>"'
  // The one name this mod registered; the other name belongs to someone else.
  const command: { name?: CommandName } = {}

  on('session.start', async ($, e, next) => {
    // Never replace another command: register only a name nobody else holds.
    let free: CommandName[]
    try {
      free = freeCommandNames(await $.command.list(), $.plugin.name)
    } catch (err) {
      log($, `tasknames: the command list could not be read (${errorText(err)}); no slash command registered, ::name calls still work`)
      return next(e)
    }
    for (const name of free) {
      try {
        await $.command.register({ name, description: DESCRIPTION, argumentHint: hint })
        command.name = name
        break
      } catch {
        // taken meanwhile, or refused: try the next free name
      }
    }
    if (command.name === undefined) {
      log($, 'tasknames: /task and /tn are both taken by other commands; no slash command registered, ::name calls still work')
    }
    return next(e)
  })

  on('prompt.submit', async ($, e, next) => {
    const isAllowed = isAllowedOrigin(e.origin, extraOrigins)
    if (!isAllowed || e.isMeta === true || e.command !== undefined || !e.text.includes('::')) {
      if (!isAllowed && e.text.includes('::') && tokenize(e.text).some(t => t.isCallForm)) {
        log($, `tasknames: a ${e.origin.kind} prompt is not expanded`)
      }
      return next(e)
    }
    let r: ExpandResult
    try {
      const root = await libraryRoot($, options)
      r = await expandPrompt(e.text, e.context, { fs: fsPort($), sha256: webSha256, root, cache })
    } catch (err) {
      // A fault before `next`: drop with its cause when the text holds a call token.
      if (!holdsCallToken(e.text)) return next(e)
      restoreDraft($, e)
      return { drop: faultReason(errorText(err)) }
    }
    for (const w of r.warnings) {
      if (w.startsWith('no task library')) {
        if (notices.isMissingShown) continue
        notices.isMissingShown = true
      }
      log($, `tasknames: ${w}`)
    }
    if (r.kind === 'pass') return next(e)
    if (r.kind === 'drop') {
      restoreDraft($, e)
      return { drop: `tasknames: ${r.reason}; prompt not sent` }
    }
    for (const line of r.receipts) log($, line)
    return next({ ...e, context: [...(e.context ?? []), ...r.entries] })
  }).catch(($, e, next) => {
    const d = decide(e, next.called, extraOrigins)
    if (d.action === 'next') return next(e)
    restoreDraft($, e)
    return { drop: d.reason }
  })

  on('command.run', { command: 'task' }, async ($, e, next) => (command.name === 'task' ? runTask($, e.args, options, cache) : next(e)))
  on('command.run', { command: 'tn' }, async ($, e, next) => (command.name === 'tn' ? runTask($, e.args, options, cache) : next(e)))
}
