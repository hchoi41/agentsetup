// The runner's library root: resolved by the host's own path rules.

import { posix, win32 } from 'node:path'

/**
 * The library root for a command-line argument. On Windows the path is resolved
 * and its backslashes become forward slashes, as the hooks module writes it; on
 * POSIX a backslash is an ordinary file-name character and is kept.
 */
export const rootOf = (p: string, platform: NodeJS.Platform = process.platform, cwd: string = process.cwd()): string =>
  platform === 'win32' ? win32.resolve(cwd, p).replace(/\\/g, '/') : posix.resolve(cwd, p)
