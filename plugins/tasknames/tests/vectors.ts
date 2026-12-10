// Shared test vectors: grammar, frontmatter, secret classes (built at run time),
// fixture task files and the golden expand vector. Synthetic task names only.

/** A task with params, shadows and a child call: it must parse (its summary is a bare value with spaces and an apostrophe). */
export const WEEKLY_REVIEW = [
  '---',
  'format: 1',
  'name: weekly_review',
  'rev: 3',
  "summary: Review last week's work across active projects and list next actions.",
  'params:',
  '  - { name: period, type: string, required: true, example: "2026-W49" }',
  '  - { name: depth, type: enum, choices: "quick|normal|deep", default: normal }',
  'shadows: ""',
  'aliases: ""',
  '---',
  '## Goal',
  '... {{arg:period}} ...',
  '## Steps',
  '## Done when',
  '## Constraints',
  '## Output',
  '',
].join('\n')

/** A parameterless task v0.1 can expand. */
export const DAILY_NOTE = [
  '---',
  'format: 1',
  'name: daily_note',
  'rev: 2',
  "summary: Write today's note from the open items of the current project.",
  'shadows: ""',
  'aliases: ""',
  '---',
  '## Goal',
  'Write a short note for today that lists the open items.',
  '## Steps',
  '1. Read the open items.',
  '2. Group them by topic.',
  '## Done when',
  'Every open item appears once.',
  '## Constraints',
  'Plain text only.',
  '## Output',
  'A bullet list.',
  '',
].join('\n')

export const TIDY_DESK = [
  '---',
  'format: 1',
  'name: tidy_desk',
  'rev: 1',
  'summary: List files in the working folder that look like leftovers.',
  '---',
  '## Goal',
  'Name leftover scratch files; delete nothing.',
  '',
].join('\n')

/** Same bytes as DAILY_NOTE, with a BOM and CRLF line ends. */
export const DAILY_NOTE_CRLF_BOM = '\ufeff' + DAILY_NOTE.replace(/\n/g, '\r\n')

export const GOLDEN_CALL = '::daily_note()'

/**
 * Golden expand hash for GOLDEN_CALL over DAILY_NOTE: sha256 over the entry
 * without its `path:` line, followed by one NUL byte. Asserted by the kit
 * tests and the runner tests alike; it does not depend on the library root.
 */
export const GOLDEN_HASH = 'ef1a09f0614a07d7765e3bc16d1f15b2275233deaff429fcce24b66a90bb0de3'

/** sha256 of DAILY_NOTE's bytes (LF, no BOM). */
export const DAILY_NOTE_SHA256 = '969304c92b614c1ca8e9bf6e20abf5209202e6ba50d0a005bd3d462b4d77f7d0'

/** Grammar vectors: text → expected token names (in order) and whether each is a call form. */
export const GRAMMAR_VECTORS: ReadonlyArray<{ text: string; names: string[]; callForms?: boolean[]; errors?: boolean[] }> = [
  { text: 'use std::vector here', names: [] },
  { text: 'a::before', names: [] },
  { text: 'see (::close(fd))', names: ['close'], callForms: [true] },
  { text: 'call ::GetLastError( now', names: [] },
  { text: '::daily_note', names: ['daily_note'], callForms: [false] },
  { text: 'do ::daily_note() then ::tidy_desk.', names: ['daily_note', 'tidy_desk'], callForms: [true, false] },
  { text: '```\n::daily_note()\n```\n', names: [] },
  { text: 'inline `::daily_note()` stays', names: [] },
  { text: 'escaped \\::daily_note() stays', names: [] },
  { text: '::review(note="holds ::x( and {{arg:y}}")', names: ['review'], callForms: [true], errors: [false] },
  { text: '::review(period=2026-W49, depth=deep)', names: ['review'], callForms: [true], errors: [false] },
  { text: '::review(a={{arg:y}})', names: ['review'], callForms: [true], errors: [true] },
  { text: '::review(period=A, B)', names: ['review'], callForms: [true], errors: [true] },
  { text: '"::daily_note" and [::tidy_desk]', names: ['daily_note', 'tidy_desk'] },
  { text: 'x ::Daily ::a.b.c.d ::ok', names: ['ok'] },
]

/** The body-only child call vector. */
export const CHILD_CALL = '::child(period={{arg:period}})'

// ---- secret fixtures, built from fragments at run time so no key-shaped literal is stored ----

const pseudoRandom = (n: number, seed: number): string => {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
  let x = seed
  let out = ''
  for (let i = 0; i < n; i++) {
    x = (x * 1103515245 + 12345) % 2147483648
    out += alphabet[(x >>> 8) % alphabet.length]
  }
  return out
}

/** One line per secret class, each built at run time. */
export const secretFixtures = (): Record<string, string> => ({
  'private-key': ['-----BEGIN', 'RSA', 'PRIVATE', 'KEY-----'].join(' '),
  'github-token': 'gh' + 'p_' + 'Zx'.repeat(10) + '01',
  'cloud-key': 'AK' + 'IA' + 'QWERTYUIOPASDFGH',
  'cloud-key-sk': 's' + 'k-' + 'abcdefghij'.repeat(3),
  'cloud-key-xox': 'xo' + 'xb-' + '1234567890-abcdef',
  assignment: 'pass' + 'word' + ' = ' + 'hunter' + '22',
  'high-entropy': pseudoRandom(48, 7),
})

/** Usual spellings of a secret assignment; each must be an `assignment` hit. Built from fragments. */
export const assignmentVectors = (): string[] => [
  'DB_' + 'PASS' + 'WORD=' + 'hunter' + '22',
  'GITHUB_' + 'TOK' + 'EN=' + 'abc123',
  'client_' + 'sec' + 'ret: ' + 'abcd',
  'access_' + 'tok' + 'en: ' + 'abcd',
  '"pass' + 'word": "' + 'hunter' + '22"',
]

/** The class each fixture must be reported as. */
export const SECRET_CLASS_OF: Record<string, string> = {
  'private-key': 'private-key',
  'github-token': 'github-token',
  'cloud-key': 'cloud-key',
  'cloud-key-sk': 'cloud-key',
  'cloud-key-xox': 'cloud-key',
  assignment: 'assignment',
  'high-entropy': 'high-entropy',
}

/** A task file whose body holds one secret line. */
export const taskWithSecret = (name: string, secretLine: string): string =>
  ['---', 'format: 1', `name: ${name}`, 'rev: 1', 'summary: A fixture.', '---', '## Goal', secretLine, ''].join('\n')

export const simpleTask = (name: string, body: string, extra: string[] = []): string =>
  ['---', 'format: 1', `name: ${name}`, 'rev: 1', 'summary: A fixture.', ...extra, '---', body, ''].join('\n')
