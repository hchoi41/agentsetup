// Kit test helpers: a fixture file system served through the test's own `fs.*`
// hooks (the kit has no fs), stubs for log and fill, and prompt/command drivers.

import type { On } from 'claude-code'

export type Files = Record<string, string>

const norm = (p: string): string => p.replace(/\\/g, '/').replace(/(.)\/+$/, '$1')

export type Served = {
  logs: string[]
  fills: string[]
  submitted: Array<{ text: string; context: readonly string[] | undefined }>
  /** Every slash-command name the mod asked to register, in order. */
  registered: string[]
}

/** Paths whose look is refused, per operation: the refusal is a deny, not ENOENT. */
export type Faults = {
  stat?: (path: string) => boolean
  exists?: (path: string) => boolean
  read?: (path: string) => boolean
  /** When set, every `env.get` is refused. */
  env?: boolean
  /** Environment values served instead of the default USERPROFILE. */
  envValues?: Record<string, string>
  /** The engine platform `session.info` answers; default `windows`. Null: the call is refused. */
  platform?: 'macos' | 'windows' | 'wsl' | 'linux' | 'unknown' | null
  /** Slash-command names whose registration is refused (taken by someone else). */
  takenNames?: string[]
  /** What `command.list` answers: the commands already there. Null: the call is refused. */
  listed?: Array<{ name: string; description: string; source: 'builtin' | 'plugin' | 'user' | 'mcp'; plugin?: string }> | null
}

/** The `$.fs.stat` rejection for a missing path ends this way (types: "rejects ` failed: ENOENT` last"). */
export const missing = (p: string): string => `stat ${p} failed: ENOENT`

/** Serves `files` (absolute path → text) and directories implied by them. */
export function serveFixtures(on: On, files: Files, extraDirs: string[] = [], faults: Faults = {}): Served {
  const served: Served = { logs: [], fills: [], submitted: [], registered: [] }
  const paths = new Map<string, string>(Object.entries(files).map(([k, v]) => [norm(k), v]))
  const dirs = new Set<string>(extraDirs.map(norm))
  for (const p of paths.keys()) {
    let d = p
    while (d.lastIndexOf('/') > 0) {
      d = d.slice(0, d.lastIndexOf('/'))
      dirs.add(d)
    }
  }
  on('fs.stat', (_$, e) => {
    const p = norm(e.path)
    if (faults.stat?.(p) === true) return { deny: `refused by a rule: ${p}` }
    const text = paths.get(p)
    if (text !== undefined) return { value: { kind: 'file', size: text.length, mtimeMs: 1000, isLink: false } }
    if (dirs.has(p)) return { value: { kind: 'dir', size: 0, mtimeMs: 0, isLink: false } }
    return { deny: missing(p) }
  })
  on('fs.exists', (_$, e) => {
    const p = norm(e.path)
    if (faults.exists?.(p) === true) return { deny: `refused by a rule: ${p}` }
    return { value: paths.has(p) || dirs.has(p) }
  })
  on('fs.list', (_$, e) => {
    const p = norm(e.path)
    if (!dirs.has(p)) return { deny: `no such folder: ${p}` }
    const out: Array<{ name: string; kind: 'file' | 'dir'; size: number; mtimeMs: number; isLink: boolean }> = []
    for (const [f, text] of paths) {
      if (f.startsWith(p + '/') && !f.slice(p.length + 1).includes('/')) {
        out.push({ name: f.slice(p.length + 1), kind: 'file', size: text.length, mtimeMs: 1000, isLink: false })
      }
    }
    for (const d of dirs) {
      if (d.startsWith(p + '/') && !d.slice(p.length + 1).includes('/')) {
        out.push({ name: d.slice(p.length + 1), kind: 'dir', size: 0, mtimeMs: 0, isLink: false })
      }
    }
    return { value: out }
  })
  on('fs.read', (_$, e) => {
    if (faults.read?.(norm(e.path)) === true) return { deny: `refused by a rule: ${norm(e.path)}` }
    const text = paths.get(norm(e.path))
    return text === undefined ? { deny: `no such file: ${e.path}` } : { value: text }
  })
  on('ui.log', (_$, e) => {
    served.logs.push(e.text)
    return { value: undefined }
  })
  on('prompt.fill', (_$, e) => {
    served.fills.push(e.text)
    return { isFilled: true, text: e.text, cursor: e.text.length }
  })
  on('prompt.submit', (_$, e) => {
    served.submitted.push({ text: e.text, context: e.context })
    return { text: e.text, context: e.context }
  })
  on('session.info', () => {
    if (faults.platform === null) return { deny: 'session.info refused by a rule' as string }
    return { value: { transcriptPath: 'C:/fixture/transcript.jsonl', platform: faults.platform ?? ('windows' as const) } }
  })
  on('command.list', () => {
    if (faults.listed === null) return { deny: 'command.list refused by a rule' as string }
    return { value: faults.listed ?? [] }
  })
  on('command.register', (_$, e) => {
    served.registered.push(e.name)
    if (faults.takenNames?.includes(e.name) === true) return { deny: `the name ${e.name} is taken` }
    return { value: { command: e.name } }
  })
  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  on('env.get', (_$, e) => {
    if (faults.env === true) return { deny: 'env refused by a rule' }
    if (faults.envValues !== undefined) return { value: faults.envValues[e.name] }
    return { value: e.name === 'USERPROFILE' ? 'C:\\Users\\someone' : undefined }
  })
  return served
}

export type Kind = 'composer' | 'bridge' | 'sdk' | 'peer' | 'task-notification'

/** A prompt as the engine raises it from the given origin. */
export const promptFrom = (kind: Kind, text: string, context?: string[]) =>
  context === undefined
    ? { text, wait: false, origin: { kind } as { kind: 'composer' } }
    : { text, wait: false, origin: { kind } as { kind: 'composer' }, context }

export const PRESENTATION = { isFullscreen: false, columns: 80 }

export const commandArgs = (args: string) => ({
  command: 'task',
  args,
  origin: { kind: 'composer' as const },
  presentation: PRESENTATION,
})

/** Starts the session, so the mod registers its slash command (`/task`, else `/tn`). */
export const startSession = async ($: { session: { start: (e: { cwd: string; surface: 'terminal'; isInteractive: boolean }) => Promise<unknown> } }) => {
  await $.session.start({ cwd: 'C:/fixture', surface: 'terminal', isInteractive: true })
}
