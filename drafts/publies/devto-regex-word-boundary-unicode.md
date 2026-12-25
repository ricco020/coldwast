---
devto_id: 5366227
url: https://dev.to/ricco020/javascript-regex-b-and-w-break-on-cafe-naive-and-ellada-the-u-flag-does-not-fix-it-5578
published: 2026-12-25
title: "JavaScript regex \\b and \\w break on café, naïve and Ελλάδα (the u flag does not fix it)"
tags: javascript, regex, unicode, webdev
link: https://coldwa.st/regex-tester.html
verified: Node 22.22.2 (V8), outputs pasted as printed
---

A search box that highlights whole words, written the obvious way:

```js
const re = new RegExp(`\\b${word}\\b`, 'i')
```

It works on `cat`. It fails on `café`. Here is what Node 22 prints, line by line:

```
/\bcafé\b/.test('café crème')          false
/\bcafé\b/u.test('café crème')         false
/\bcafé\b/.test('cafés')               true
/\bcaf\b/.test('café')                 true
/\bécole/i.test('Une école')           false
/\bécole/i.test('Uneécole')            true
```

The regex refuses the real word and accepts the wrong ones (`cafés`, and `caf` inside `café`).

## Why

In JavaScript, `\w` is exactly `[A-Za-z0-9_]`, and `\b` is defined as the boundary between a `\w` character and a non-`\w` character. `é` is not in `\w`, so the engine sees `caf|é` as a word boundary and `é| ` as no boundary at all (two non-word characters side by side).

The `u` flag does not change this. It makes the regex read code points instead of UTF-16 units and enables `\p{...}`, but `\w` and `\b` keep their ASCII meaning. The same thing happens with every script that is not Latin ASCII:

```
'naïve résumé'.match(/\b\w+\b/g)        ["na","ve","r","sum"]
'naïve résumé'.match(/\w+/gu)           ["na","ve","r","sum"]
'Ελλάδα και'.match(/\b\w+\b/g)          null
/\bк\b/u.test('кот')                    false
/\bcafé\b/ui.test('CAFÉ')               false
```

One odd exception: with both `i` and `u`, case folding lets `\w` match `ſ` (U+017F, long s) and `K` (U+212A, Kelvin sign), because they fold to `s` and `k`. `/\w/iu.test('ſ')` is `true`, `/\w/i.test('ſ')` is `false`. So `\w` is not even the same set across flag combinations.

Python 3 behaves differently, which is why code ported from Python breaks: `re.findall(r'\b\w+\b', 'naïve résumé')` returns `['naïve', 'résumé']`, because `str` patterns are Unicode-aware by default.

## Fix 1: build your own boundary with lookarounds

Replace `\b` with "not preceded / not followed by a letter, digit or underscore", using Unicode properties (needs the `u` or `v` flag):

```js
const WORD = '[\\p{L}\\p{M}\\p{N}_]'
const wholeWord = (w) =>
  new RegExp(`(?<!${WORD})${escapeRegExp(w)}(?!${WORD})`, 'iu')

const re = wholeWord('café')
re.test('café crème')   // true
re.test('cafés')        // false
re.test('décafé')       // false
```

`\p{L}` covers letters of every script, `\p{N}` digits, and `\p{M}` combining marks. Keep `\p{M}`: text pasted from macOS or some PDFs often stores `é` as `e` + U+0301 (combining acute). Without `\p{M}` in the class, a search for `cafe` matches inside `cafe\u0301` (the accent is not a letter, so it counts as a boundary). With `\p{M}`, it does not. Normalising first with `str.normalize('NFC')` is still a good idea so that `café` written either way compares equal.

Lookbehind is supported in every current browser (Safari since 16.4).

For tokenising, the same class replaces `\w+`:

```
'naïve résumé'.match(/[\p{L}\p{N}_]+/gu)   ["naïve","résumé"]
```

## Fix 2: let the platform segment words

If the goal is "split text into words" rather than "match a pattern", `Intl.Segmenter` knows the rules per language, including scripts without spaces such as Japanese or Thai:

```js
const seg = new Intl.Segmenter('fr', { granularity: 'word' })
;[...seg.segment('naïve résumé, café!')]
  .filter((s) => s.isWordLike)
  .map((s) => s.segment)
// ["naïve", "résumé", "café"]
```

## Checklist

- `\b`, `\w`, `\W`, `\B` are ASCII in JavaScript, with or without `u`.
- Use `(?<![\p{L}\p{M}\p{N}_])` and `(?![\p{L}\p{M}\p{N}_])` for whole-word matching on real text.
- Escape user input before putting it in `new RegExp`.
- Normalise to NFC before matching text from unknown sources.
- Test with at least one accented word, one Greek or Cyrillic word and one decomposed `e\u0301`.

You can paste these patterns and test strings into the [coldwa.st regex tester](https://coldwa.st/regex-tester.html), which runs the browser's own JavaScript engine with the flags you type, so what you see is what your code gets.
