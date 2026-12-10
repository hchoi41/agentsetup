// Call tokenizer: one linear pass, no backtracking regex.

export type CallArg = {
  /** Present for `key=value`; absent for the positional first argument. */
  key?: string
  /** The literal value, or the parameter name of a `{{arg:<param>}}` slot. */
  value: string
  /** True when the value is a `{{arg:<param>}}` slot (task bodies only). */
  isSlot?: true
}

export type Token = {
  name: string
  /** Offset of the first `:`. */
  start: number
  /** Offset just past the token (past `)` for the call form). */
  end: number
  /** True when `(` follows the name with no space. */
  isCallForm: boolean
  args: CallArg[]
  /** Why the argument list could not be read; the token still counts as a call. */
  error?: string
  /** The token's text as typed. */
  raw: string
}

export type TokenizeOptions = {
  /** Body mode: a child argument value may be one `{{arg:<param>}}` slot. */
  isBody?: boolean
}

const isLower = (c: string | undefined): boolean => c !== undefined && c >= 'a' && c <= 'z'
const isDigit = (c: string | undefined): boolean => c !== undefined && c >= '0' && c <= '9'
const isNameChar = (c: string | undefined): boolean => isLower(c) || isDigit(c) || c === '_'
const isWordChar = (c: string | undefined): boolean =>
  c !== undefined && (isNameChar(c) || (c >= 'A' && c <= 'Z'))
const isSpace = (c: string | undefined): boolean =>
  c === ' ' || c === '\t' || c === '\n' || c === '\r' || c === '\f' || c === '\v' || c === '\u00a0'
const OPENERS = new Set(['(', '[', '{', '"', "'", '\u201c', '\u2018', '<'])

const MAX_SEGMENT = 41
const MAX_SEGMENTS = 3

/** Reads a task name at `pos`; answers its end, or -1 when no valid name stands there. */
const readName = (text: string, pos: number): number => {
  let i = pos
  let segments = 0
  for (;;) {
    if (!isLower(text[i])) return segments === 0 ? -1 : i - 1 // a trailing '.' is not part of the name
    const segStart = i
    while (isNameChar(text[i])) i++
    if (i - segStart > MAX_SEGMENT) return -1
    segments++
    if (text[i] === '.' && isLower(text[i + 1]) && segments < MAX_SEGMENTS) {
      i++
      continue
    }
    if (text[i] === '.' && isLower(text[i + 1])) return -1 // a fourth segment
    if (isWordChar(text[i])) return -1
    return i
  }
}

type ArgsResult = { args: CallArg[]; end: number } | { error: string; end: number }

const skipBlanks = (text: string, pos: number): number => {
  let i = pos
  while (text[i] === ' ' || text[i] === '\t') i++
  return i
}

/** The longest argument list read, `(` to `)` inclusive. Past it the call is an error at once. */
export const MAX_ARG_LIST = 2000

/**
 * Where a bare value that starts at `j` stops: the first whitespace, `,`, `)`, `"`,
 * `{{` or `</` at or after `j`, or the end of the text. Memoised over one tokenize
 * pass: a start inside the last scanned stretch reuses its stop, so a run of
 * overlapping calls (`::a(::a(::a(`) costs one scan, not one each.
 */
type BareScanner = (j: number) => number

const makeBareScanner = (text: string): BareScanner => {
  let from = -1
  let to = -1
  return j => {
    if (j >= from && j <= to) return to
    let p = j
    while (p < text.length) {
      const c = text[p]
      if (isSpace(c) || c === ',' || c === ')' || c === '"') break
      if (c === '{' && text[p + 1] === '{') break
      if (c === '<' && text[p + 1] === '/') break
      p++
    }
    from = j
    to = p
    return p
  }
}

const TOO_LONG = `an argument list may not be longer than ${MAX_ARG_LIST} characters`

/**
 * Reads `( ... )` starting at the `(`, inside a window of MAX_ARG_LIST characters.
 * Quoted values of successive calls never overlap and bare values are memoised,
 * so the whole pass stays linear.
 */
const readArgs = (text: string, open: number, isBody: boolean, bareEnd: BareScanner): ArgsResult => {
  const limit = Math.min(text.length, open + MAX_ARG_LIST)
  const isCut = limit < text.length // the window ends before the text does
  const args: CallArg[] = []
  let i = skipBlanks(text, open + 1)
  if (isCut && i >= limit) return { error: TOO_LONG, end: limit }
  if (text[i] === ')') return { args, end: i + 1 }
  for (;;) {
    const argStart = i
    let key: string | undefined
    if (isLower(text[i])) {
      let k = i
      while (k < limit && isNameChar(text[k])) k++
      if (isCut && k >= limit) return { error: TOO_LONG, end: limit }
      if (text[k] === '=') {
        key = text.slice(i, k)
        i = k + 1
      }
    }
    if (key === undefined && args.length > 0) {
      return { error: 'only the first argument may be positional', end: argStart }
    }
    if (text[i] === '"') {
      let value = ''
      let j = i + 1
      for (;;) {
        if (j >= limit) return { error: isCut ? TOO_LONG : 'unclosed quoted value', end: j }
        const c = text[j]
        if (c === '\n') return { error: 'a quoted value may not hold a newline', end: j }
        if (c === '\\') {
          const n = text[j + 1]
          if (n === undefined || n === '\n') return { error: 'bad escape in a quoted value', end: j }
          value += n
          j += 2
          continue
        }
        if (c === '"') break
        value += c
        j++
      }
      args.push(key === undefined ? { value } : { key, value })
      i = j + 1
    } else if (isBody && text.startsWith('{{arg:', i)) {
      // A parameter name is at most 41 characters: look for `}}` only that far.
      const window = text.slice(i + 6, Math.min(limit, i + 6 + 43))
      const rel = window.indexOf('}}')
      const param = rel < 0 ? '' : window.slice(0, rel)
      if (!/^[a-z][a-z0-9_]{0,40}$/.test(param)) return { error: 'bad {{arg:}} slot', end: i }
      args.push(key === undefined ? { value: param, isSlot: true } : { key, value: param, isSlot: true })
      i = i + 6 + rel + 2
    } else {
      const j = bareEnd(i)
      if (isCut && j >= limit) return { error: TOO_LONG, end: limit }
      if (text[j] === '{' && text[j + 1] === '{') return { error: 'a bare value may not hold {{', end: j }
      if (text[j] === '<' && text[j + 1] === '/') return { error: 'a bare value may not hold </', end: j }
      if (j === i) return { error: 'empty argument value', end: i }
      const value = text.slice(i, j)
      args.push(key === undefined ? { value } : { key, value })
      i = j
    }
    i = skipBlanks(text, i)
    if (isCut && i >= limit) return { error: TOO_LONG, end: limit }
    if (text[i] === ',') {
      i = skipBlanks(text, i + 1)
      if (isCut && i >= limit) return { error: TOO_LONG, end: limit }
      continue
    }
    if (text[i] === ')') return { args, end: i + 1 }
    return { error: 'expected "," or ")" in the argument list', end: i }
  }
}

type LinePrefix = {
  /** Where the line's content starts. */
  at: number
  /** How many `>` the prefix passed. */
  quotes: number
  /** Column (tab stops of 4) where the content starts, relative to the innermost blockquote's content. */
  col: number
  /** Column of the content after the last list marker, relative the same way, if any. */
  markerCol?: number
}

/**
 * Passes one `>` at `k` (absolute column `col`) and its optional space. A tab
 * after `>` counts as that space plus the rest of its tab stop, which stays
 * indentation. Answers the new position, the absolute column, and the column
 * where the blockquote's content starts (the base later columns are measured from).
 */
const passQuote = (text: string, k: number, col: number): { k: number; col: number; base: number } => {
  let at = k + 1
  let c = col + 1
  if (text[at] === ' ') return { k: at + 1, col: c + 1, base: c + 1 }
  if (text[at] === '\t') {
    const base = c + 1
    c = nextCol('\t', c)
    return { k: at + 1, col: c, base }
  }
  return { k: at, col: c, base: c }
}

/** The Markdown column after the character `c` at column `col`: a tab moves to the next stop of 4. */
const nextCol = (c: string | undefined, col: number): number => (c === '\t' ? col + 4 - (col % 4) : col + 1)

/**
 * Skips a line's container prefix outside a fence: indentation, blockquote
 * markers (`>`) and list-item markers (`-`, `*`, `+`, `1.`, `1)` followed by a
 * blank), in any order and nesting. Each character of the prefix is read once.
 */
const linePrefix = (text: string, start: number): LinePrefix => {
  let k = start
  let col = 0
  let base = 0
  let quotes = 0
  let markerCol: number | undefined
  let isAfterMarker = false
  for (;;) {
    while (text[k] === ' ' || text[k] === '\t') col = nextCol(text[k++], col)
    if (isAfterMarker) markerCol = col - base
    isAfterMarker = false
    const c = text[k]
    if (c === '>') {
      quotes++
      ;({ k, col, base } = passQuote(text, k, col))
      markerCol = undefined // a list marker outside the quote does not indent its content
      continue
    }
    if ((c === '-' || c === '*' || c === '+') && (text[k + 1] === ' ' || text[k + 1] === '\t')) {
      k += 1
      col++
      isAfterMarker = true
      continue
    }
    if (isDigit(c)) {
      let d = k
      while (isDigit(text[d]) && d - k < 9) d++
      if ((text[d] === '.' || text[d] === ')') && (text[d + 1] === ' ' || text[d + 1] === '\t')) {
        col += d + 1 - k
        k = d + 1
        isAfterMarker = true
        continue
      }
    }
    return markerCol === undefined ? { at: k, col: col - base, quotes } : { at: k, col: col - base, quotes, markerCol }
  }
}

/**
 * Inside a fence: passes exactly `quotes` blockquote markers (list markers are
 * fenced text, not containers) and the indentation after them. Answers where
 * the content starts, or -1 when the line has fewer `>` than the fence: the
 * blockquote that held the fence has ended.
 */
const fencedPrefix = (text: string, start: number, quotes: number): { at: number; col: number } | undefined => {
  let k = start
  let col = 0
  let base = 0
  for (let q = 0; q < quotes; q++) {
    while (text[k] === ' ' || text[k] === '\t') col = nextCol(text[k++], col)
    if (text[k] !== '>') return undefined
    ;({ k, col, base } = passQuote(text, k, col))
  }
  while (text[k] === ' ' || text[k] === '\t') col = nextCol(text[k++], col)
  return { at: k, col: col - base }
}

export const tokenize = (text: string, options: TokenizeOptions = {}): Token[] => {
  const isBody = options.isBody === true
  const tokens: Token[] = []
  const bareEnd = makeBareScanner(text)
  // Inline code ends at a blank line, as a Markdown paragraph does: the closing
  // backticks are searched only up to the end of the current paragraph.
  const BLANK = /\n[ \t]*(?:\n|$)/g
  let paraStart = 0
  let paraEnd = -1 // offset of the blank line that ends the paragraph holding i
  let para = ''
  let failedTicks = new Set<number>() // backtick run lengths with no closing run in this paragraph
  // An open code fence: its character and length, how many `>` quote it, and the
  // content column of the list item that holds it (0: no list item; it never ends by dedent).
  let fence: { char: string; length: number; quotes: number; indent: number } | undefined
  // Content column of the list item the last lines belong to, outside fences.
  let listCol: number | undefined
  let isPrevBlank = true
  let i = 0
  while (i < text.length) {
    const atLineStart = i === 0 || text[i - 1] === '\n'
    if (atLineStart) {
      const lineEnd = text.indexOf('\n', i)
      const next = lineEnd < 0 ? text.length : lineEnd + 1
      if (fence !== undefined) {
        const fp = fencedPrefix(text, i, fence.quotes)
        const isBlank = fp !== undefined && text.slice(fp.at, next).trim() === ''
        if (fp === undefined || (!isBlank && fence.indent > 0 && fp.col < fence.indent)) {
          // The blockquote or list item that held the fence ended: so did the fence.
          fence = undefined
          listCol = undefined
        } else {
          const k = fp.at
          const ch = text[k]
          let run = 0
          if (ch === fence.char) while (text[k + run] === ch) run++
          if (run >= fence.length && fp.col - fence.indent <= 3 && text.slice(k + run, next).trim() === '') fence = undefined
          isPrevBlank = isBlank
          i = next
          continue
        }
      }
      const { at: k, col, quotes, markerCol } = linePrefix(text, i)
      const isBlank = text.slice(k, next).trim() === ''
      if (markerCol !== undefined) listCol = markerCol
      else if (!isBlank && listCol !== undefined && col < listCol && isPrevBlank) listCol = undefined
      isPrevBlank = isBlank
      const ch = text[k]
      let run = 0
      if (ch === '`' || ch === '~') while (text[k + run] === ch) run++
      if (run >= 3 && ch !== undefined) {
        const indent = markerCol ?? (listCol !== undefined && col >= listCol ? listCol : 0)
        fence = { char: ch, length: run, quotes, indent }
        i = next
        continue
      }
    }
    const c = text[i]
    // A backslash escapes the next backslash or backtick: `\`` is no code-span start.
    if (c === '\\' && (text[i + 1] === '`' || text[i + 1] === '\\')) {
      i += 2
      continue
    }
    if (c === '`') {
      let n = 0
      while (text[i + n] === '`') n++
      if (i >= paraEnd) {
        BLANK.lastIndex = i
        const blank = BLANK.exec(text)
        paraStart = i
        paraEnd = blank === null ? text.length : blank.index
        para = text.slice(paraStart, paraEnd)
        failedTicks = new Set<number>()
      }
      if (!failedTicks.has(n)) {
        const ticks = '`'.repeat(n)
        let from = i + n - paraStart
        let found = -1
        for (;;) {
          const at = para.indexOf(ticks, from)
          if (at < 0) break
          let m = 0
          while (para[at + m] === '`') m++
          if (m === n) {
            found = at + paraStart
            break
          }
          from = at + m
        }
        if (found >= 0) {
          i = found + n
          continue
        }
        failedTicks.add(n)
      }
      i += n
      continue
    }
    if (c === '\\' && text[i + 1] === ':' && text[i + 2] === ':') {
      i += 3
      continue
    }
    if (c === ':' && text[i + 1] === ':') {
      const prev = text[i - 1]
      const isBoundary = i === 0 || isSpace(prev) || (prev !== undefined && OPENERS.has(prev))
      if (!isBoundary) {
        i += 2
        continue
      }
      const nameEnd = readName(text, i + 2)
      if (nameEnd < 0) {
        i += 2
        continue
      }
      const name = text.slice(i + 2, nameEnd)
      if (text[nameEnd] === '(') {
        const r = readArgs(text, nameEnd, isBody, bareEnd)
        if ('error' in r) {
          tokens.push({ name, start: i, end: nameEnd + 1, isCallForm: true, args: [], error: r.error, raw: text.slice(i, nameEnd + 1) })
          i = nameEnd + 1
          continue
        }
        tokens.push({ name, start: i, end: r.end, isCallForm: true, args: r.args, raw: text.slice(i, r.end) })
        i = r.end
        continue
      }
      tokens.push({ name, start: i, end: nameEnd, isCallForm: false, args: [], raw: text.slice(i, nameEnd) })
      i = nameEnd
      continue
    }
    i++
  }
  return tokens
}

/** Edit distance with an early cap; small inputs only (names of at most 125 characters). */
export const editDistance = (a: string, b: string): number => {
  const prev = new Array<number>(b.length + 1)
  const cur = new Array<number>(b.length + 1)
  for (let j = 0; j <= b.length; j++) prev[j] = j
  for (let i = 1; i <= a.length; i++) {
    cur[0] = i
    for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1
      cur[j] = Math.min((prev[j] ?? 0) + 1, (cur[j - 1] ?? 0) + 1, (prev[j - 1] ?? 0) + cost)
    }
    for (let j = 0; j <= b.length; j++) prev[j] = cur[j] ?? 0
  }
  return prev[b.length] ?? 0
}
