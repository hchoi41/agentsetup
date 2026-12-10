// The prompt hook's fault path: pure, no I/O.

import { tokenize } from './grammar.ts'

export type DecideInput = {
  text: string
  origin?: { kind?: unknown } | undefined
  isMeta?: boolean | undefined
  command?: unknown
}

export type Decision = { action: 'next' } | { action: 'drop'; reason: string }

export const BUILTIN_ORIGINS: readonly string[] = ['composer', 'bridge']

/** `extraOrigins` read defensively: anything but a list of strings is empty. */
export const readExtraOrigins = (value: unknown): string[] =>
  Array.isArray(value) && value.every(v => typeof v === 'string') ? [...value] : []

export const isAllowedOrigin = (origin: DecideInput['origin'], extraOrigins: unknown): boolean => {
  const kind = origin?.kind
  if (typeof kind !== 'string') return false
  return BUILTIN_ORIGINS.includes(kind) || readExtraOrigins(extraOrigins).includes(kind)
}

/** True when the text holds a call token; falls back to a plain `::` test only if the tokenizer throws. */
export const holdsCallToken = (text: string, tokenizer: (t: string) => readonly unknown[] = tokenize): boolean => {
  try {
    return tokenizer(text).length > 0
  } catch {
    return text.includes('::')
  }
}

export const FAULT_REASON = 'tasknames: the task expansion failed; prompt not sent'

/** The drop reason for a fault whose cause is known: the cause goes in the line. */
export const faultReason = (cause: string): string =>
  `tasknames: the task expansion failed (${cause.replace(/\s+/g, ' ').slice(0, 300)}); prompt not sent`

export const decide = (
  e: DecideInput,
  nextCalled: boolean,
  extraOrigins: unknown,
  tokenizer: (t: string) => readonly unknown[] = tokenize,
): Decision => {
  if (nextCalled) return { action: 'next' }
  if (!isAllowedOrigin(e.origin, extraOrigins)) return { action: 'next' }
  if (e.isMeta === true || e.command !== undefined) return { action: 'next' }
  if (typeof e.text !== 'string') return { action: 'next' }
  return holdsCallToken(e.text, tokenizer) ? { action: 'drop', reason: FAULT_REASON } : { action: 'next' }
}
