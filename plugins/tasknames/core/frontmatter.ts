// Hand-written reader for the `format: 1` frontmatter subset.
// No YAML library: the hooks module has no Node and no dynamic import.

import { normalizeText } from './normalize.ts'

export type Scalar = number | boolean | string

export type ParamType = 'string' | 'int' | 'enum'

export type Param = {
  name: string
  type: ParamType
  required: boolean
  default?: Scalar
  example?: Scalar
  choices?: string[]
}

export type ParsedTask = {
  format: number
  name: string
  rev: number
  summary: string
  shadows: string
  aliases: string
  params: Param[]
  /** The LF-normalised, BOM-stripped text after the closing `---` line. */
  body: string
}

export type ParseResult =
  | { ok: true; task: ParsedTask }
  | { ok: false; error: string; isUpdateRequired?: true }

export const SUPPORTED_FORMAT = 1

export const UPDATE_MESSAGE = 'update tasknames'

const KEYS = new Set(['format', 'name', 'rev', 'summary', 'shadows', 'aliases'])
const PKEYS = new Set(['name', 'type', 'required', 'default', 'example', 'choices'])
const PARAM_TYPES = new Set(['string', 'int', 'enum'])

export const TASK_NAME = /^[a-z][a-z0-9_]{0,40}(\.[a-z][a-z0-9_]{0,40}){0,2}$/
export const PARAM_NAME = /^[a-z][a-z0-9_]{0,40}$/
const INT = /^(0|[1-9][0-9]{0,8})$/

type Cut<T> = { value: T; end: number } | { error: string }

/** dq = '"' { char except '"' "\" LF | "\" ( '"' | "\" ) } '"', starting at `start`. */
export const readDq = (s: string, start: number): Cut<string> => {
  if (s[start] !== '"') return { error: 'expected "' }
  let out = ''
  for (let i = start + 1; i < s.length; i++) {
    const c = s[i]
    if (c === '"') return { value: out, end: i + 1 }
    if (c === '\n') return { error: 'newline inside a quoted value' }
    if (c === '\\') {
      const n = s[i + 1]
      if (n === '"' || n === '\\') {
        out += n
        i++
        continue
      }
      return { error: 'bad escape in a quoted value' }
    }
    out += c
  }
  return { error: 'unclosed quoted value' }
}

const classify = (raw: string): Scalar => {
  if (INT.test(raw)) return Number(raw)
  if (raw === 'true') return true
  if (raw === 'false') return false
  return raw
}

/** scalar = int | "true" | "false" | dq | bare, matched against the whole rest of the line. */
export const readScalar = (s: string): { value: Scalar } | { error: string } => {
  if (s.startsWith('"')) {
    const dq = readDq(s, 0)
    if ('error' in dq) return dq
    if (dq.end !== s.length) return { error: 'text after a quoted value' }
    return { value: dq.value }
  }
  if (s.length === 0) return { error: 'empty value' }
  if (s[0] === ' ') return { error: 'value starts with a space' }
  if (s.endsWith(' ')) return { error: 'trailing space' }
  return { value: classify(s) }
}

/** pmap = "{ " pair { ", " pair } " }" */
export const readPmap = (s: string): { value: Record<string, Scalar> } | { error: string } => {
  if (!s.startsWith('{ ') || !s.endsWith(' }')) return { error: 'a param must be written { key: value, ... }' }
  const out: Record<string, Scalar> = {}
  let pos = 2
  for (;;) {
    const colon = s.indexOf(': ', pos)
    if (colon < 0) return { error: 'expected "key: value" in a param' }
    const key = s.slice(pos, colon)
    if (!PKEYS.has(key)) return { error: `unknown param key "${key}"` }
    if (key in out) return { error: `duplicate param key "${key}"` }
    pos = colon + 2
    let end: number
    if (s[pos] === '"') {
      const dq = readDq(s, pos)
      if ('error' in dq) return dq
      out[key] = dq.value
      end = dq.end
    } else {
      end = pos
      while (end < s.length && s[end] !== ',' && s[end] !== '"' && !s.startsWith(' }', end)) end++
      if (s[end] === '"') return { error: 'a bare param value may not hold "' }
      if (end === pos) return { error: `empty value for "${key}"` }
      out[key] = classify(s.slice(pos, end))
    }
    if (s.startsWith(', ', end)) {
      pos = end + 2
      continue
    }
    if (end === s.length - 2 && s.startsWith(' }', end)) return { value: out }
    return { error: 'expected ", " or " }" after a param value' }
  }
}

const toParam = (m: Record<string, Scalar>): { value: Param } | { error: string } => {
  const name = m['name']
  if (typeof name !== 'string' || !PARAM_NAME.test(name)) return { error: 'param needs a name matching [a-z][a-z0-9_]{0,40}' }
  const type = m['type'] ?? 'string'
  if (typeof type !== 'string' || !PARAM_TYPES.has(type)) return { error: `param ${name}: type must be string, int or enum` }
  const required = m['required'] ?? false
  if (typeof required !== 'boolean') return { error: `param ${name}: required must be true or false` }
  const param: Param = { name, type: type as ParamType, required }
  if ('default' in m) param.default = m['default']
  if ('example' in m) param.example = m['example']
  if (type === 'enum') {
    const choices = m['choices']
    if (typeof choices !== 'string' || choices.length === 0) return { error: `param ${name}: enum needs choices` }
    param.choices = choices.split('|')
  }
  return { value: param }
}

/** Finds `format: <x>` ahead of everything else so a newer file is refused with the update message. */
const formatProbe = (lines: string[]): { error: string; isUpdateRequired?: true } | undefined => {
  for (const line of lines) {
    if (!line.startsWith('format: ')) continue
    const raw = line.slice('format: '.length)
    if (!INT.test(raw)) return { error: 'format must be a whole number' }
    if (Number(raw) !== SUPPORTED_FORMAT) return { error: `format ${raw}: ${UPDATE_MESSAGE}`, isUpdateRequired: true }
    return undefined
  }
  return { error: 'missing format' }
}

export const parseTaskFile = (raw: string): ParseResult => {
  const text = normalizeText(raw)
  if (!text.startsWith('---\n')) return { ok: false, error: 'file must start with a --- line' }
  const close = text.indexOf('\n---\n', 3)
  const closeAtEnd = text.endsWith('\n---') ? text.length - 4 : -1
  const closeAt = close >= 0 ? close : closeAtEnd
  if (closeAt < 0) return { ok: false, error: 'no closing --- line' }
  const head = text.slice(4, closeAt + 1)
  const body = close >= 0 ? text.slice(close + 5) : ''
  const lines = head.length === 0 ? [] : head.slice(0, -1).split('\n')

  const probe = formatProbe(lines)
  if (probe) return { ok: false, ...probe }

  const seen = new Map<string, Scalar>()
  const params: Param[] = []
  let sawParams = false
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i] ?? ''
    if (line === 'params:') {
      if (sawParams) return { ok: false, error: 'duplicate params' }
      sawParams = true
      while ((lines[i + 1] ?? '').startsWith('  - ')) {
        i++
        const pm = readPmap((lines[i] ?? '').slice(4))
        if ('error' in pm) return { ok: false, error: `line ${i + 2}: ${pm.error}` }
        const p = toParam(pm.value)
        if ('error' in p) return { ok: false, error: `line ${i + 2}: ${p.error}` }
        if (params.some(q => q.name === p.value.name)) return { ok: false, error: `duplicate param ${p.value.name}` }
        params.push(p.value)
      }
      continue
    }
    const colon = line.indexOf(': ')
    if (colon < 0) return { ok: false, error: `line ${i + 2}: expected "key: value"` }
    const key = line.slice(0, colon)
    if (!KEYS.has(key)) return { ok: false, error: `line ${i + 2}: unknown key "${key}"` }
    if (seen.has(key)) return { ok: false, error: `line ${i + 2}: duplicate key "${key}"` }
    const sc = readScalar(line.slice(colon + 2))
    if ('error' in sc) return { ok: false, error: `line ${i + 2}: ${sc.error}` }
    seen.set(key, sc.value)
  }

  const format = seen.get('format')
  const name = seen.get('name')
  const rev = seen.get('rev')
  const summary = seen.get('summary')
  if (typeof name !== 'string' || !TASK_NAME.test(name)) return { ok: false, error: 'name must match ^[a-z][a-z0-9_]{0,40}(\\.[a-z][a-z0-9_]{0,40}){0,2}$' }
  if (typeof rev !== 'number') return { ok: false, error: 'rev must be a whole number' }
  if (summary === undefined) return { ok: false, error: 'missing summary' }
  const str = (v: Scalar | undefined): string => (v === undefined ? '' : String(v))
  return {
    ok: true,
    task: {
      format: format as number,
      name,
      rev,
      summary: str(summary),
      shadows: str(seen.get('shadows')),
      aliases: str(seen.get('aliases')),
      params,
      body,
    },
  }
}
