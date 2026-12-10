// tasknames runner (Node 22.18+ on 22.x, or 23.6+, runs this .ts file directly).
//   node runner/runner.ts expand <libRoot> "<text>"
//   node runner/runner.ts lint <libRoot>
//   node runner/runner.ts push-checked <remote> <branch> [--repo <dir>]
// Exits non-zero on any error. Not imported by the hooks module.

import { promises as fsp } from 'node:fs'
import { resolve } from 'node:path'
import { expandPrompt } from '../core/expand.ts'
import { formatLint, lintLibrary } from '../core/lint.ts'
import { isMissingError, webSha256 } from '../core/ports.ts'
import type { Fs, FsKind } from '../core/ports.ts'
import { checkRepoTop, makeGit, pushChecked } from './git.ts'
import { rootOf } from './paths.ts'

const USAGE = [
  'usage:',
  '  node runner/runner.ts expand <libRoot> "<text>"',
  '  node runner/runner.ts lint <libRoot>',
  '  node runner/runner.ts push-checked <remote> <branch> [--repo <dir>]',
].join('\n')

export const nodeFs: Fs = {
  readText: async p => fsp.readFile(p, 'utf8'),
  stat: async p => {
    try {
      const s = await fsp.stat(p)
      const kind: FsKind = s.isFile() ? 'file' : s.isDirectory() ? 'dir' : 'other'
      return { kind, size: s.size, mtimeMs: s.mtimeMs }
    } catch (err) {
      if (isMissingError(err)) return undefined
      throw err
    }
  },
  list: async p =>
    (await fsp.readdir(p, { withFileTypes: true })).map(d => ({
      name: d.name,
      kind: d.isFile() ? 'file' : d.isDirectory() ? 'dir' : 'other',
    })),
  exists: async p => {
    try {
      await fsp.stat(p)
      return true
    } catch (err) {
      // ENOENT/ENOTDIR only; EACCES and the rest are faults, not "not there".
      if (isMissingError(err)) return false
      throw err
    }
  },
}


const main = async (argv: string[]): Promise<number> => {
  const [cmd, ...rest] = argv
  if (cmd === 'expand' && rest.length === 2) {
    const root = rootOf(rest[0] ?? '')
    const r = await expandPrompt(rest[1] ?? '', [], { fs: nodeFs, sha256: webSha256, root })
    for (const w of r.warnings) process.stderr.write(`note: ${w}\n`)
    if (r.kind === 'drop') {
      process.stderr.write(`tasknames: ${r.reason}; prompt not sent\n`)
      return 2
    }
    if (r.kind === 'pass') {
      process.stdout.write('tasknames: no task call to expand\nexpand-hash: none\n')
      return 0
    }
    for (const line of r.receipts) process.stdout.write(`${line}\n`)
    process.stdout.write('\n')
    for (const e of r.entries) process.stdout.write(`${e}\n\n`)
    process.stdout.write(`expand-hash: ${r.hash}\n`)
    return 0
  }
  if (cmd === 'lint' && rest.length === 1) {
    const report = await lintLibrary(nodeFs, rootOf(rest[0] ?? ''), webSha256)
    process.stdout.write(`${formatLint(report)}\n`)
    return report.ok ? 0 : 1
  }
  if (cmd === 'push-checked' && (rest.length === 2 || (rest.length === 4 && rest[2] === '--repo'))) {
    const repo = rest.length === 4 ? resolve(rest[3] ?? '.') : process.cwd()
    const git = makeGit(repo)
    // The library folder must be its own repository's top, checked before any fetch.
    const notTop = checkRepoTop(git, repo)
    if (notTop !== undefined) {
      process.stderr.write(`tasknames push-checked: ${notTop}; nothing pushed\n`)
      return 1
    }
    const r = pushChecked(git, rest[0] ?? '', rest[1] ?? '')
    ;(r.ok ? process.stdout : process.stderr).write(`tasknames push-checked: ${r.message}\n`)
    return r.ok ? 0 : 1
  }
  process.stderr.write(`${USAGE}\n`)
  return 64
}

main(process.argv.slice(2)).then(
  code => {
    process.exitCode = code
  },
  err => {
    process.stderr.write(`tasknames runner error: ${err instanceof Error ? err.message : String(err)}\n`)
    process.exitCode = 1
  },
)
