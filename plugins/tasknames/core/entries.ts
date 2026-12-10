// Entry text, expand hash and limits.

import type { ParsedTask } from './frontmatter.ts'
import type { CallArg } from './grammar.ts'
import { utf8 } from './ports.ts'
import type { Sha256 } from './ports.ts'

export const NEW_ENTRIES_LIMIT = 20_000
export const CONTEXT_LIMIT = 200_000

export const INSTRUCTION_LINE = 'The user invoked this task; do it with these arguments.'
export const REREAD_LINE = 'If this definition is no longer in context, re-read the file at the path: line below and compare rev.'

export const escapeAttr = (s: string): string =>
  s.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

const quoteValue = (v: string): string => `"${v.replace(/\\/g, '\\\\').replace(/"/g, '\\"')}"`

/** The canonical spelling of a parsed call: `::name()` or `::name(key="value", ...)`. */
export const canonicalCall = (name: string, args: readonly CallArg[]): string =>
  `::${name}(${args.map(a => (a.key === undefined ? quoteValue(a.value) : `${a.key}=${quoteValue(a.value)}`)).join(', ')})`

/** The body as the entry carries it: LF-normalised, BOM-stripped, trailing line ends removed. */
export const entryBody = (body: string): string => body.replace(/\n+$/, '')

export type EntryInput = {
  task: ParsedTask
  sha256: string
  /** The canonical call (canonicalCall). */
  invokedAs: string
  absPath: string
  scope?: string
}

/**
 * One context entry. Lines joined by LF; no closing tag; the last line is `path:`.
 */
export const buildEntry = (input: EntryInput): string =>
  [
    `<tasknames:task name="${escapeAttr(input.task.name)}" rev="${input.task.rev}" sha256="${input.sha256}" scope="${escapeAttr(input.scope ?? 'tasklib')}" invoked-as="${escapeAttr(input.invokedAs)}">`,
    INSTRUCTION_LINE,
    entryBody(input.task.body),
    REREAD_LINE,
    `path: ${input.absPath}`,
  ].join('\n')

/** An entry without its final `path:` line (and without the LF before it). */
export const hashedPart = (entry: string): string => {
  const cut = entry.lastIndexOf('\npath: ')
  return cut < 0 ? entry : entry.slice(0, cut)
}

/**
 * Expand hash: sha256 over, for each entry in order, its UTF-8 bytes without
 * the final `path:` line, each followed by one NUL byte.
 */
export const expandHash = async (entries: readonly string[], sha256: Sha256): Promise<string> => {
  const parts = entries.map(e => utf8(hashedPart(e)))
  const total = parts.reduce((n, p) => n + p.length + 1, 0)
  const all = new Uint8Array(total)
  let at = 0
  for (const p of parts) {
    all.set(p, at)
    at += p.length
    all[at] = 0
    at += 1
  }
  return sha256(all)
}

export type LimitResult = { ok: true } | { ok: false; reason: string }

export const checkLimits = (existingContext: readonly string[] | undefined, entries: readonly string[]): LimitResult => {
  const added = entries.reduce((n, e) => n + e.length, 0)
  if (added > NEW_ENTRIES_LIMIT) {
    return { ok: false, reason: `the task entries hold ${added} characters, over the ${NEW_ENTRIES_LIMIT} limit for one prompt` }
  }
  const existing = (existingContext ?? []).reduce((n, e) => n + e.length, 0)
  if (existing + added > CONTEXT_LIMIT) {
    return { ok: false, reason: `context would hold ${existing + added} characters, over the ${CONTEXT_LIMIT} limit` }
  }
  return { ok: true }
}
