// Frontmatter parsing and the call-grammar vectors.

import { expect, test } from 'claude-code/testing'
import { tokenize } from '../core/grammar.ts'
import { parseTaskFile, readPmap, readScalar } from '../core/frontmatter.ts'
import { normalizeText } from '../core/normalize.ts'
import { CHILD_CALL, DAILY_NOTE, DAILY_NOTE_CRLF_BOM, GRAMMAR_VECTORS, WEEKLY_REVIEW, simpleTask } from './vectors.ts'

test('grammar vectors: names, call forms and argument errors', () => {
  for (const v of GRAMMAR_VECTORS) {
    const tokens = tokenize(v.text)
    expect(tokens.map(t => t.name), v.text).toEqual(v.names)
    if (v.callForms) expect(tokens.map(t => t.isCallForm), v.text).toEqual(v.callForms)
    if (v.errors) expect(tokens.map(t => t.error !== undefined), v.text).toEqual(v.errors)
  }
})

test('a quoted value holding ::x( and {{arg:y}} stays one literal argument', () => {
  const [t] = tokenize('::review(note="holds ::x( and {{arg:y}}")')
  expect(t?.args).toEqual([{ key: 'note', value: 'holds ::x( and {{arg:y}}' }])
})

test('the body-only child call reads a {{arg:}} slot; a prompt cannot', () => {
  const [t] = tokenize(CHILD_CALL, { isBody: true })
  expect(t?.args).toEqual([{ key: 'period', value: 'period', isSlot: true }])
  expect(tokenize(CHILD_CALL)[0]?.error).toBeDefined()
})

test('the tokenizer stays linear on long hostile input', () => {
  const hostile = 'x ' + '`'.repeat(5000) + ' ::a'.repeat(5000) + '::'.repeat(20000)
  const started = Date.now()
  const tokens = tokenize(hostile)
  expect(tokens.length).toBe(5000)
  expect(Date.now() - started < 2000).toBe(true)
})

test('the argument reader is bounded: hostile call lists stay linear', () => {
  // Each of these entered the unbounded argument scan before the fix (200 KB: 12 s).
  for (const [hostile, count] of [
    ['::a('.repeat(50_000), 50_000],
    ['(::a(b='.repeat(30_000), 30_000],
    ['::a("'.repeat(50_000), 50_000],
    ['(::a(b={{arg:'.repeat(20_000), 20_000],
  ] as const) {
    const started = Date.now()
    const tokens = tokenize(hostile)
    const took = Date.now() - started
    expect(tokens.length, hostile.slice(0, 12)).toBe(count)
    expect(tokens.every(t => t.error !== undefined), hostile.slice(0, 12)).toBe(true)
    expect(took < 2000, `${hostile.slice(0, 12)}: ${took} ms`).toBe(true)
  }
  const started = Date.now()
  tokenize('(::a(b={{arg:'.repeat(20_000), { isBody: true })
  expect(Date.now() - started < 2000).toBe(true)
})

test('an argument list longer than MAX_ARG_LIST is an error; a long one under it reads', () => {
  const long = '::r(note="' + 'x'.repeat(2100) + '")'
  expect(tokenize(long)[0]?.error?.includes('longer than 2000')).toBe(true)
  const ok = '::r(note="' + 'x'.repeat(1900) + '")'
  expect(tokenize(ok)[0]?.error).toBeUndefined()
})

test('inline code does not run across a blank line', () => {
  expect(tokenize('a ` stray\n\n::daily_note() and ` b').map(t => t.name)).toEqual(['daily_note'])
  expect(tokenize('a ` stray\n  \t\n::daily_note() and ` b').map(t => t.name)).toEqual(['daily_note'])
  expect(tokenize('a `code\n::daily_note()` b').map(t => t.name)).toEqual([])
  expect(tokenize('`x`\n\n`::y()`\n\n::z').map(t => t.name)).toEqual(['z'])
  const started = Date.now()
  tokenize('`` a\n\n`'.repeat(30_000))
  expect(Date.now() - started < 2000).toBe(true)
})

test('a task with params, shadows and a child call parses', () => {
  const r = parseTaskFile(WEEKLY_REVIEW)
  expect(r.ok).toBe(true)
  if (!r.ok) return
  expect(r.task.name).toBe('weekly_review')
  expect(r.task.rev).toBe(3)
  expect(r.task.summary).toBe("Review last week's work across active projects and list next actions.")
  expect(r.task.params).toEqual([
    { name: 'period', type: 'string', required: true, example: '2026-W49' },
    { name: 'depth', type: 'enum', required: false, default: 'normal', choices: ['quick', 'normal', 'deep'] },
  ])
  expect(r.task.shadows).toBe('')
  expect(r.task.aliases).toBe('')
})

test('EBNF vectors: bare, pbare stops, dq escapes', () => {
  expect(readScalar("Review last week's work")).toEqual({ value: "Review last week's work" })
  expect(readScalar('12')).toEqual({ value: 12 })
  expect(readScalar('012')).toEqual({ value: '012' })
  expect(readScalar('true')).toEqual({ value: true })
  expect(readScalar('"a \\"q\\" and \\\\ b"')).toEqual({ value: 'a "q" and \\ b' })
  expect('error' in readScalar('"bad \\n escape"')).toBe(true)
  expect('error' in readScalar('trailing ')).toBe(true)
  expect('error' in readScalar('"x" tail')).toBe(true)
  expect(readPmap('{ name: a b, type: string }')).toEqual({ value: { name: 'a b', type: 'string' } })
  expect(readPmap('{ name: a, default: x y }')).toEqual({ value: { name: 'a', default: 'x y' } })
  expect(readPmap('{ name: a, example: "1, 2 }" }')).toEqual({ value: { name: 'a', example: '1, 2 }' } })
  expect('error' in readPmap('{ name: a,type: string }')).toBe(true)
  expect('error' in readPmap('{ name: a, colour: red }')).toBe(true)
})

test('files outside the subset are refused', () => {
  expect(parseTaskFile('no frontmatter').ok).toBe(false)
  expect(parseTaskFile(simpleTask('x', 'b', ['# a comment'])).ok).toBe(false)
  expect(parseTaskFile(simpleTask('x', 'b', ['calls: y'])).ok).toBe(false)
  expect(parseTaskFile(simpleTask('Bad_Name', 'b')).ok).toBe(false)
  const future = parseTaskFile(simpleTask('x', 'b').replace('format: 1', 'format: 3'))
  expect(future.ok).toBe(false)
  if (!future.ok) expect(future.error.includes('update tasknames')).toBe(true)
})

test('CRLF and BOM parse to the same task as LF', () => {
  expect(normalizeText(DAILY_NOTE_CRLF_BOM)).toBe(DAILY_NOTE)
  expect(parseTaskFile(DAILY_NOTE_CRLF_BOM)).toEqual(parseTaskFile(DAILY_NOTE))
})

test('a call inside a fence inside a blockquote is not live', () => {
  for (const fence of ['~~~', '```']) {
    const text = ['> quoted:', `> ${fence}`, '> ::daily_note()', `> ${fence}`, 'after ::tidy_desk'].join('\n')
    expect(tokenize(text).map(t => t.name), fence).toEqual(['tidy_desk'])
    const nested = ['>> ' + fence, '>> ::daily_note()', '>> ' + fence].join('\n')
    expect(tokenize(nested).map(t => t.name), fence).toEqual([])
    const tight = ['>' + fence, '>::daily_note()', '>' + fence].join('\n')
    expect(tokenize(tight).map(t => t.name), fence).toEqual([])
  }
})

test('a fence opened in a blockquote ends with the blockquote', () => {
  const text = ['> ~~~', '> ::daily_note()', '', 'outside ::tidy_desk'].join('\n')
  expect(tokenize(text).map(t => t.name)).toEqual(['tidy_desk'])
  // inside a top-level fence, a quoted fence line is content, not a close
  const inner = ['~~~', '> ~~~', '::daily_note()', '~~~', '::tidy_desk'].join('\n')
  expect(tokenize(inner).map(t => t.name)).toEqual(['tidy_desk'])
})

test('a call inside a fence inside a list item is not live', () => {
  const cases = [
    ['- item', '  ```', '  ::daily_note()', '  ```'],
    ['10. item', '    ```', '    ::daily_note()', '    ```'],
    ['- item', '  - nested', '      ~~~', '      ::daily_note()', '      ~~~'],
    ['- ```', '  ::daily_note()', '  ```'],
    ['1) ~~~', '   ::daily_note()', '   ~~~'],
    ['> - ```', '>   ::daily_note()', '>   ```'],
  ]
  for (const lines of cases) {
    expect(tokenize([...lines, 'then ::tidy_desk'].join('\n')).map(t => t.name), lines.join(' | ')).toEqual(['tidy_desk'])
  }
  // a list item without a fence keeps its call live
  expect(tokenize('- run ::daily_note()\n> and ::tidy_desk').map(t => t.name)).toEqual(['daily_note', 'tidy_desk'])
})

test('the tokenizer stays linear on long quote and list prefixes', () => {
  for (const line of ['> '.repeat(20_000), '- '.repeat(20_000), '1. '.repeat(20_000), ' '.repeat(40_000)]) {
    const text = (line + '::a\n').repeat(20)
    const started = Date.now()
    const tokens = tokenize(text)
    const took = Date.now() - started
    expect(tokens.length, line.slice(0, 4)).toBe(20)
    expect(took < 2000, `${line.slice(0, 4)}: ${took} ms`).toBe(true)
  }
})

test('inside a top-level fence, a list-marked fence line is fenced text, not a close', () => {
  for (const fence of ['~~~', '```']) {
    const text = [fence, `- ${fence}`, '::daily_note()', `1. ${fence}`, '::daily_note()', fence, 'then ::tidy_desk'].join('\n')
    expect(tokenize(text).map(t => t.name), fence).toEqual(['tidy_desk'])
  }
})

test('an unclosed fence in a list item ends with the item; the next item is live', () => {
  const cases = [
    ['- ```', '  code', '- run ::daily_note()'],
    ['- item', '  ~~~', '  code', '', '  more code', '- run ::daily_note()'],
    ['1. ~~~', '   code', '2. run ::daily_note()'],
    ['- item', '  ```', '  code', 'plain ::daily_note()'],
    ['> - ```', '>   code', '> - run ::daily_note()'],
  ]
  for (const lines of cases) {
    expect(tokenize(lines.join('\n')).map(t => t.name), lines.join(' | ')).toEqual(['daily_note'])
  }
  // a blank line inside the item's fence does not end it
  expect(tokenize(['- ```', '  a', '', '  ::daily_note()', '  ```'].join('\n')).map(t => t.name)).toEqual([])
})

test('tabs count to the next stop of 4: a tab-indented line stays inside a list item fence', () => {
  const cases = [
    ['- ```', '\t::daily_note()', '  ```'],
    ['1. ~~~', '\t::daily_note()', '   ~~~'],
    ['- item', ' \t```', '\t::daily_note()', '\t```'],
    ['> - ```', '>\t::daily_note()', '>   ```'],
  ]
  for (const lines of cases) {
    expect(tokenize([...lines, 'then ::tidy_desk'].join('\n')).map(t => t.name), JSON.stringify(lines)).toEqual(['tidy_desk'])
  }
  // a tab-indented list marker opens an item at its tab column
  expect(tokenize(['\t- ```', '\t  ::daily_note()', '- ::tidy_desk'].join('\n')).map(t => t.name)).toEqual(['tidy_desk'])
})

test('an escaped backtick starts no code span', () => {
  // without the escape rule, \` would pair with the opening backtick of the example
  const text = 'write \\` for a tick; then `run ::daily_note() now` as shown'
  expect(tokenize(text).map(t => t.name)).toEqual([])
  expect(tokenize('a \\` b ::tidy_desk c `x`').map(t => t.name)).toEqual(['tidy_desk'])
  // an escaped backslash leaves the backtick live
  expect(tokenize('a \\\\`::daily_note()` b').map(t => t.name)).toEqual([])
  expect(tokenize('\\`'.repeat(50_000) + ' ::a').map(t => t.name)).toEqual(['a'])
})

test('fence columns are measured from the blockquote content, a tab after > giving its optional space', () => {
  // a list item "-<tab>" inside a quote: content at column 5 of the quote's content
  for (const call of ['>      ::daily_note()', ' >      ::daily_note()', '>\t    ::daily_note()']) {
    const text = [' > -\t~~~', call, '> ::tidy_desk'].join('\n')
    expect(tokenize(text).map(t => t.name), JSON.stringify(call)).toEqual(['tidy_desk'])
  }
  // ">\t~~~" closes a quoted fence: the next line is live, inside or outside the quote
  for (const after of ['::daily_note()', '> ::daily_note()']) {
    const text = ['> ~~~', '> code', '>\t~~~', after].join('\n')
    expect(tokenize(text).map(t => t.name), after).toEqual(['daily_note'])
  }
})
