---
devto_id: 5364712
url: https://dev.to/ricco020/typeerror-replaceall-called-with-a-non-global-regexp-argument-and-4-other-replaceall-traps-o1e
published: 2026-12-25
link: https://coldwa.st/regex-tester.html
verified: Node 22.22.2
---

```js
'a-b-c'.replaceAll(/-/, '+')
// TypeError: String.prototype.replaceAll called with a non-global RegExp argument
```

That message comes from V8, so you see it in Node and Chrome. Every output below was checked in Node 22.22.2.

## 1. A regex passed to replaceAll must have the g flag

The spec makes a non-global regex an error instead of quietly replacing only the first match. `matchAll` has the same rule and throws `String.prototype.matchAll called with a non-global RegExp argument`. The sticky flag alone does not count: `/-/y` throws too.

```js
'a-b-c'.replaceAll(/-/g, '+')   // 'a+b+c'
'a-b-c'.replaceAll(/-/gi, '+')  // 'a+b+c', extra flags are fine
```

## 2. The regex comes from a variable

You cannot edit a literal you do not own. Rebuild it from `source` and `flags`, and only add `g` when it is missing, because duplicate flags throw `SyntaxError: Invalid flags supplied to RegExp constructor 'gg'`:

```js
const global = re.flags.includes('g')
  ? re
  : new RegExp(re.source, re.flags + 'g')
// /-/i becomes /-/gi
```

## 3. A plain string does not need a regex at all

```js
'a.b.c'.replaceAll('.', '_')   // 'a_b_c'
'a.b.c'.replace('.', '_')      // 'a_b.c', first occurrence only
'a.b.c'.replace(/./g, '_')     // '_____', the dot matches any character
```

The third line is the classic bug when someone "upgrades" a string to a regex to get the global behaviour. If you must build a regex from user text, escape it first:

```js
const escape = t => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
escape('1+1=2?')   // '1\+1=2\?'
```

## 4. The replacement string is still special

`replaceAll` with a string pattern treats the pattern literally, but not the replacement. `$$` is one dollar and `$&` is the whole match:

```js
'price: $5'.replaceAll('$5', '$$5')  // 'price: $5', not 'price: $$5'
'x'.replaceAll('x', '$&$&')          // 'xx'
```

A function replacement returns text that is used as is, so no `$` code applies. Its second argument is the offset of the match:

```js
'a-b'.replaceAll(/-/g, (m, off) => `[${off}]`)  // 'a[1]b'
```

## 5. Named groups in the replacement

```js
'2026-12-25'.replaceAll(
  /(?<y>\d{4})-(?<m>\d\d)-(?<d>\d\d)/g,
  '$<d>/$<m>/$<y>'
)
// '25/12/2026'
```

`$1`, `$2` work too, but names keep working when someone reorders the groups.

## Check the groups before the replacement

Most replacement bugs are really match bugs: the pattern catches more or less than you thought, or the group you reference is not the one you meant. Paste the pattern and a few real inputs into a browser [regex tester](https://coldwa.st/regex-tester.html) (JavaScript engine, nothing uploaded) and look at the matches and capture groups before you write the replacement string.
