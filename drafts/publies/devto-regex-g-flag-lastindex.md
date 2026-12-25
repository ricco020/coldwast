---
devto_id: 5363760
url: https://dev.to/ricco020/why-regexptest-returns-true-false-true-with-the-g-flag-44mc
published: 2026-12-25
link: https://coldwa.st/regex-tester.html
verified: Node 22.22.2
---

Three identical calls, three different answers:

```js
const re = /cat/g
re.test('cat') // true
re.test('cat') // false
re.test('cat') // true
```

The engine is not broken. The `g` flag turns a regex into a cursor, and `test()` moves that cursor. Every result below was checked in Node 22.22.2.

## The state lives in lastIndex

A regex with `g` (or `y`) starts each `test()` or `exec()` at `re.lastIndex`. On success, `lastIndex` points just past the match. On failure, it goes back to 0.

```js
const re = /cat/g
re.test('cat')  // true,  re.lastIndex === 3
re.test('cat')  // false, search starts at 3, nothing left, lastIndex reset to 0
re.test('cat')  // true,  back from the start
```

## The bug it causes in real code

A shared global regex used as a validator:

```js
const digits = /^\d+$/g

digits.test('123') // true,  lastIndex === 3
digits.test('42')  // false, search starts at index 3 of a 2-character string
digits.test('42')  // true,  lastIndex was reset by the failure
```

The second input is valid and still rejected. In a form, that means a correct value fails every other submit.

Same thing inside `filter`:

```js
const r = /a\d/g
;['a1', 'a2', 'a3', 'a4'].filter(s => r.test(s))
// ['a1', 'a3']
```

Each success leaves `lastIndex` at 2, so the next two-character string is searched from its end and fails, which resets the cursor for the one after. Half the items vanish.

The sticky flag `y` uses the same `lastIndex`, with the extra rule that the match must start exactly there:

```js
const y = /foo/y
y.lastIndex = 3
y.test('barfoo') // true, lastIndex === 6
y.test('barfoo') // false
```

## Three fixes

```js
// 1. No g for a yes/no question (the right default)
if (/^\d+$/.test(input)) { /* ... */ }

// 2. Reset before each use if the regex must stay global
re.lastIndex = 0
re.test(s)

// 3. Create the regex where you use it: a literal is a new object on each evaluation
function hasCat(s) {
  return /cat/g.test(s) // true, true, true
}
```

## Related g-flag traps

`match()` with `g` drops capture groups:

```js
const s = 'x=1, y=2'
s.match(/(\w)=(\d)/g) // ['x=1', 'y=2'], no groups, no index
```

`matchAll()` keeps groups and positions:

```js
[...s.matchAll(/(\w)=(\d)/g)].map(m => [m[1], m[2], m.index])
// [['x', '1', 0], ['y', '2', 5]]
```

`matchAll()` and `replaceAll()` refuse a regex without `g`:

```
TypeError: String.prototype.matchAll called with a non-global RegExp argument
TypeError: String.prototype.replaceAll called with a non-global RegExp argument
```

`search()` ignores `g` and leaves `lastIndex` as it was. `split()` does not read `lastIndex` either, so sharing a global regex with those two is safe.

## Hand-written exec loops and empty matches

A pattern that can match the empty string (`/x*/g`) does not advance `lastIndex` on an empty match, so a plain `while (exec)` loop never ends. Bump it yourself:

```js
const re = /x*/g
let m
while ((m = re.exec('ab')) !== null) {
  if (m.index === re.lastIndex) re.lastIndex++
  // use m
}
```

`matchAll()` does that bump internally (`'ab'.matchAll(/x*/g)` yields 3 empty matches and stops), one more reason to prefer it over a manual loop.

## Quick rule

`g` is for scanning a whole string (`matchAll`, `replace`, `exec` loops). For "does it match?", leave it out.

To see how flags change matches and groups on your own pattern, there is a regex tester at [coldwa.st/regex-tester](https://coldwa.st/regex-tester.html). It runs in the browser and uploads nothing.
