// Library lint and the secret scan. One scanSecrets for /task lint and the runner.

import { UPDATE_MESSAGE } from './frontmatter.ts'
import { hasConflictMarkers, libraryBusy, loadIndex, TASK_SUFFIX } from './resolve.ts'
import { tokenize } from './grammar.ts'
import type { Fs, Sha256 } from './ports.ts'

export type SecretClass = 'private-key' | 'github-token' | 'cloud-key' | 'assignment' | 'high-entropy'

export type SecretHit = {
  class: SecretClass
  /** 1-based line number. */
  line: number
}

// Built from parts so that publish scanners do not flag the pattern itself.
const PRIVATE_KEY = new RegExp('-----BEGIN [A-Z0-9 ]*PRIVATE' + ' KEY-----')
const GITHUB = new RegExp('(?<![A-Za-z0-9_])(ghp_|gho_|ghs_|ghu_|github' + '_pat_)[A-Za-z0-9_]{8,}')
const AWS = /(?<![A-Za-z0-9])AKIA[0-9A-Z]{16}(?![0-9A-Za-z])/
const SK = /(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{20,}/
const SLACK = /(?<![A-Za-z0-9])xox[bp]-[A-Za-z0-9-]{8,}/
// No left boundary: DB_PASSWORD=, GITHUB_TOKEN=, client_secret: and access_token: all count.
// A closing quote may stand before the separator ("password": "x").
const ASSIGNMENT = /(password|passwd|token|secret|api_key)["']?\s*[:=]\s*(\S+)/i
const RUN = /[A-Za-z0-9+/=_-]{32,}/g

/** Shannon entropy in bits per character. */
export const entropy = (s: string): number => {
  const counts = new Map<string, number>()
  for (const c of s) counts.set(c, (counts.get(c) ?? 0) + 1)
  let h = 0
  for (const n of counts.values()) {
    const p = n / s.length
    h -= p * Math.log2(p)
  }
  return h
}

export const ENTROPY_THRESHOLD = 4.0

export const scanSecrets = (text: string): SecretHit[] => {
  const hits: SecretHit[] = []
  const lines = text.split(/\r\n|\r|\n/)
  lines.forEach((line, i) => {
    const at = i + 1
    if (PRIVATE_KEY.test(line)) hits.push({ class: 'private-key', line: at })
    if (GITHUB.test(line)) hits.push({ class: 'github-token', line: at })
    if (AWS.test(line) || SK.test(line) || SLACK.test(line)) hits.push({ class: 'cloud-key', line: at })
    const asg = ASSIGNMENT.exec(line)
    if (asg !== null) {
      const value = (asg[2] ?? '').replace(/[,;]+$/, '')
      if (value !== '' && value !== '""' && value !== "''") hits.push({ class: 'assignment', line: at })
    }
    for (const m of line.matchAll(RUN)) {
      if (entropy(m[0]) >= ENTROPY_THRESHOLD) {
        hits.push({ class: 'high-entropy', line: at })
        break
      }
    }
  })
  return hits
}

export type LintProblem = {
  file: string
  severity: 'error' | 'warning'
  message: string
}

export type LintReport = {
  ok: boolean
  root: string
  checked: number
  problems: LintProblem[]
}

const RESERVED = new Set([
  'con', 'prn', 'aux', 'nul',
  'com1', 'com2', 'com3', 'com4', 'com5', 'com6', 'com7', 'com8', 'com9',
  'lpt1', 'lpt2', 'lpt3', 'lpt4', 'lpt5', 'lpt6', 'lpt7', 'lpt8', 'lpt9',
])

export const isReservedStem = (stem: string): boolean => RESERVED.has((stem.split('.')[0] ?? '').toLowerCase())

export const lintLibrary = async (fs: Fs, root: string, sha256: Sha256): Promise<LintReport> => {
  const problems: LintProblem[] = []
  const busy = await libraryBusy(fs, root)
  if (busy !== undefined) problems.push({ file: '.', severity: 'error', message: busy })
  const index = await loadIndex(fs, root, sha256)
  if (!index.exists) {
    return { ok: false, root, checked: 0, problems: [{ file: '.', severity: 'error', message: `no library folder at ${root}` }] }
  }
  const lower = new Map<string, string>()
  for (const entry of index.entries.values()) {
    const add = (severity: LintProblem['severity'], message: string): void => {
      problems.push({ file: entry.file, severity, message })
    }
    const folded = entry.file.toLowerCase()
    const clash = lower.get(folded)
    if (clash !== undefined) add('error', `collides with ${clash} when case is ignored`)
    lower.set(folded, entry.file)
    if (isReservedStem(entry.stem)) add('error', 'uses a Windows reserved name')
    if (hasConflictMarkers(entry.text)) add('error', 'holds conflict markers')
    for (const hit of scanSecrets(entry.text)) add('error', `secret-like text (${hit.class}) at line ${hit.line}`)
    if (!entry.parsed.ok) {
      add('error', entry.parsed.error)
      continue
    }
    const task = entry.parsed.task
    if (task.name !== entry.stem) add('error', `declares name "${task.name}" but the file is ${entry.stem}${TASK_SUFFIX}`)
    if (task.aliases !== '') add('error', `aliases: ${UPDATE_MESSAGE}`)
    if (task.params.length > 0) add('warning', `declares params, which this version cannot bind: ${UPDATE_MESSAGE}`)
    if (task.body.includes('{{arg:')) add('warning', `body holds {{arg:}}, which this version cannot bind: ${UPDATE_MESSAGE}`)
    if (tokenize(task.body, { isBody: true }).length > 0) add('warning', `body calls another task, which this version cannot expand: ${UPDATE_MESSAGE}`)
  }
  return { ok: !problems.some(p => p.severity === 'error'), root, checked: index.entries.size, problems }
}

export const formatLint = (report: LintReport): string => {
  const head = report.ok
    ? `tasknames lint: ${report.checked} task file(s) in ${report.root}: no errors`
    : `tasknames lint: ${report.checked} task file(s) in ${report.root}: errors found`
  return [head, ...report.problems.map(p => `${p.severity}: ${p.file}: ${p.message}`)].join('\n')
}
