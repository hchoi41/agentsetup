// Ports: the only ways the pure core reaches the outside world.
// The hooks module wires them to `$`; the Node runner wires them to node:fs.

export type FsKind = 'file' | 'dir' | 'other'

export type FsStatInfo = {
  kind: FsKind
  size: number
  mtimeMs: number
}

export type FsListEntry = {
  name: string
  kind: FsKind
}

export type Fs = {
  /** UTF-8 text of a file; rejects when it cannot be read. */
  readText: (path: string) => Promise<string>
  /** Stat of a path, or undefined when it does not exist; rejects on any other failure (a refusal included). */
  stat: (path: string) => Promise<FsStatInfo | undefined>
  /** Entries of a directory (names only, no directory part). */
  list: (path: string) => Promise<FsListEntry[]>
  /** Whether the path exists; rejects when the look is refused or fails, never answers false for that. */
  exists: (path: string) => Promise<boolean>
}

/**
 * True only for "the path is not there": a `$.fs` rejection whose message ends
 * ` failed: ENOENT` (or ENOTDIR), or a Node error with that code. Everything
 * else, a refusal included, is a fault the caller must not read as "missing".
 */
export const isMissingError = (err: unknown): boolean => {
  if (typeof err !== 'object' || err === null) return false
  const code = (err as { code?: unknown }).code
  if (code === 'ENOENT' || code === 'ENOTDIR') return true
  const message = (err as { message?: unknown }).message
  return typeof message === 'string' && / failed: (ENOENT|ENOTDIR)$/.test(message)
}

/** The message of a caught value, for a reason line. */
export const errorText = (err: unknown): string =>
  err instanceof Error ? err.message : typeof err === 'string' ? err : String(err)

/** sha256 over bytes, lower-case hex. */
export type Sha256 = (bytes: Uint8Array) => Promise<string>

/** sha256 through Web Crypto, which both the hooks module and Node have. */
export const webSha256: Sha256 = async bytes => {
  const digest = await crypto.subtle.digest('SHA-256', bytes)
  const view = new Uint8Array(digest)
  let hex = ''
  for (const b of view) hex += b.toString(16).padStart(2, '0')
  return hex
}

export const utf8 = (text: string): Uint8Array => new TextEncoder().encode(text)

/**
 * Joins a root and a file name with one forward slash. The root is already in
 * forward slashes on Windows; on POSIX a trailing backslash is part of a file
 * name, so only `/` counts as a separator here.
 */
export const joinPath = (root: string, name: string): string => (root.endsWith('/') ? root + name : `${root}/${name}`)
