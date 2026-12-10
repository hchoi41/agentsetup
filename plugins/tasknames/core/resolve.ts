// Library index and call resolution (v0.1 reads only the global library).

import { normalizeText } from './normalize.ts'
import { parseTaskFile, UPDATE_MESSAGE } from './frontmatter.ts'
import type { ParseResult, ParsedTask } from './frontmatter.ts'
import { editDistance, tokenize } from './grammar.ts'
import type { Token } from './grammar.ts'
import { errorText, joinPath, utf8 } from './ports.ts'
import type { Fs, FsStatInfo, Sha256 } from './ports.ts'

export const TASK_SUFFIX = '.task.md'

export type IndexEntry = {
  /** File name inside the library folder. */
  file: string
  /** The file name less `.task.md`: the name it is called by. */
  stem: string
  /** Absolute path as the library root spells it. */
  path: string
  /** LF-normalised, BOM-stripped text. */
  text: string
  /** sha256 of `text` as UTF-8. */
  sha256: string
  parsed: ParseResult
  mtimeMs: number
  size: number
  /** Set when the file was listed but could not be stat-ed or read; `parsed` holds why. */
  isUnreadable?: true
}

export type LibraryIndex = {
  root: string
  exists: boolean
  entries: Map<string, IndexEntry>
}

/** Lazy index cache keyed by path, re-read when mtime or size moves. */
export type IndexCache = Map<string, IndexEntry>

export const hasConflictMarkers = (text: string): boolean => {
  for (const line of text.split('\n')) {
    if (line.startsWith('<<<<<<< ') || line === '<<<<<<<') return true
    if (line.startsWith('>>>>>>> ') || line === '>>>>>>>') return true
    if (line === '=======') return true
  }
  return false
}

/** Answers why the library may not be read now (a merge or rebase under way), or undefined. */
export const libraryBusy = async (fs: Fs, root: string): Promise<string | undefined> => {
  for (const marker of ['.git/rebase-merge', '.git/rebase-apply', '.git/MERGE_HEAD']) {
    if (await fs.exists(joinPath(root, marker))) {
      return `the library is in the middle of a merge or rebase (${marker}); finish it first`
    }
  }
  return undefined
}

export const loadIndex = async (fs: Fs, root: string, sha256: Sha256, cache?: IndexCache): Promise<LibraryIndex> => {
  const entries = new Map<string, IndexEntry>()
  const rootStat = await fs.stat(root)
  if (rootStat === undefined || rootStat.kind !== 'dir') return { root, exists: false, entries }
  const listing = await fs.list(root)
  const names = listing
    .filter(e => e.kind === 'file' && e.name.endsWith(TASK_SUFFIX))
    .map(e => e.name)
    .sort()
  for (const file of names) {
    const path = joinPath(root, file)
    const stem = file.slice(0, -TASK_SUFFIX.length)
    // A listed file that cannot be stat-ed or read stays in the index as unreadable,
    // so a call to it is refused by name instead of passing as plain text.
    const unreadable = (why: string): IndexEntry => ({
      file,
      stem,
      path,
      text: '',
      sha256: '',
      parsed: { ok: false, error: `unreadable: ${why}` },
      mtimeMs: -1,
      size: -1,
      isUnreadable: true,
    })
    let st: FsStatInfo | undefined
    let raw = ''
    try {
      st = await fs.stat(path)
      if (st === undefined) {
        entries.set(stem, unreadable('the file vanished after the folder was listed'))
        continue
      }
      const hit = cache?.get(path)
      if (hit !== undefined && hit.mtimeMs === st.mtimeMs && hit.size === st.size) {
        entries.set(hit.stem, hit)
        continue
      }
      raw = await fs.readText(path)
    } catch (err) {
      cache?.delete(path)
      entries.set(stem, unreadable(errorText(err)))
      continue
    }
    if (st === undefined) continue // unreachable: kept for the type checker
    const text = normalizeText(raw)
    const entry: IndexEntry = {
      file,
      stem,
      path,
      text,
      sha256: await sha256(utf8(text)),
      parsed: parseTaskFile(text),
      mtimeMs: st.mtimeMs,
      size: st.size,
    }
    cache?.set(path, entry)
    entries.set(entry.stem, entry)
  }
  return { root, exists: true, entries }
}

export type ResolvedCall = {
  token: Token
  entry: IndexEntry
  task: ParsedTask
}

export type Resolution = {
  calls: ResolvedCall[]
  warnings: string[]
  /** Set when the prompt must not be sent; the reasons, joined. */
  drop?: string
}

export const bypassHint = (name: string): string =>
  `to send it as plain text, put it in a code fence or write \\::${name}`

/** The nearest known name within edit distance 1 (names under 6 characters) or 2. */
export const nearName = (name: string, known: Iterable<string>): string | undefined => {
  const limit = name.length < 6 ? 1 : 2
  let best: { name: string; d: number } | undefined
  for (const k of known) {
    if (Math.abs(k.length - name.length) > limit) continue
    const d = editDistance(name, k)
    if (d <= limit && (best === undefined || d < best.d)) best = { name: k, d }
  }
  return best?.name
}

/** Why a known task cannot be called by this version (v0.1), or undefined. */
export const v01Refusal = (task: ParsedTask, token: Token): string | undefined => {
  if (token.args.length > 0) return `calls with arguments: ${UPDATE_MESSAGE}`
  if (task.params.length > 0) return `task declares params: ${UPDATE_MESSAGE}`
  if (task.aliases !== '') return `task declares aliases: ${UPDATE_MESSAGE}`
  if (task.body.includes('{{arg:')) return `task body holds {{arg:}}: ${UPDATE_MESSAGE}`
  if (tokenize(task.body, { isBody: true }).length > 0) return `task body calls another task: ${UPDATE_MESSAGE}`
  return undefined
}

export const resolveCalls = (tokens: readonly Token[], index: LibraryIndex): Resolution => {
  const calls: ResolvedCall[] = []
  const warnings: string[] = []
  const reasons: string[] = []
  const known = [...index.entries.keys()]
  for (const token of tokens) {
    const entry = index.entries.get(token.name)
    if (entry === undefined) {
      const near = nearName(token.name, known)
      if (token.isCallForm || near !== undefined) {
        const hint = near !== undefined ? ` (did you mean ::${near}?)` : ''
        reasons.push(`unknown task ::${token.name}${hint}; ${bypassHint(token.name)}`)
      } else {
        warnings.push(`::${token.name} is not a task; sent as plain text`)
      }
      continue
    }
    if (!entry.parsed.ok) {
      reasons.push(`::${token.name}: ${entry.file}: ${entry.parsed.error}`)
      continue
    }
    const task = entry.parsed.task
    if (task.name !== entry.stem) {
      reasons.push(`::${token.name}: ${entry.file} declares name "${task.name}"`)
      continue
    }
    if (hasConflictMarkers(entry.text)) {
      reasons.push(`::${token.name}: ${entry.file} holds conflict markers`)
      continue
    }
    if (token.error !== undefined) {
      reasons.push(`::${token.name}: ${token.error}; ${bypassHint(token.name)}`)
      continue
    }
    const refusal = v01Refusal(task, token)
    if (refusal !== undefined) {
      reasons.push(`::${token.name}: ${refusal}`)
      continue
    }
    calls.push({ token, entry, task })
  }
  return reasons.length > 0 ? { calls, warnings, drop: reasons.join('; ') } : { calls, warnings }
}
