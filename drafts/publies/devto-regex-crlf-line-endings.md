A regex that matches every line of a config file on Linux returns `null` on the same file saved on Windows. The pattern is fine. The file ends its lines with `\r\n`, and where that `\r` ends up depends on how you split the text. I ran every case below in Node 22 and Python 3.12 on a two line file written with `printf 'name=alice\r\nrole=admin\r\n'`, so the outputs are real. <!-- honesty-ok: tests Node 22.22.2 et Python 3.12.3 reellement executes le 25/12 sur le serveur (/tmp/crlf), sorties collees -->

## In JavaScript, the `m` flag already handles `\r\n`

This surprises people, but it works:

```js
const win = "name=alice\r\nrole=admin\r\n";
win.match(/^role=(\w+)$/m)[1];   // "admin"
win.match(/^\w+=\w+$/gm);        // ["name=alice", "role=admin"]
```

In JavaScript, `\r` is a line terminator, so with the `m` flag `$` matches just before it. Even an old Mac file with lone `\r` works: `"a=1\rb=2".match(/^b=(\d)$/m)[1]` gives `"2"`.

## The bug appears when you split on `\n` first

Most code reads a file and loops over lines:

```js
const text = fs.readFileSync("w.txt", "utf8");
for (const line of text.split("\n")) {
  line.match(/^role=(\w+)$/);      // null
}
```

`split("\n")` leaves the `\r` at the end of each line: `"role=admin\r"`. Without the `m` flag, `$` only matches at the very end of the string, and the last character is `\r`, not `admin`. Same trap with plain comparisons:

```js
line.split("=")[1] === "admin";    // false, the value is "admin\r"
```

Fixes, all checked:

```js
text.split(/\r?\n/);                       // ["name=alice", "role=admin", ""]
text.split("\n").map(l => l.trimEnd());    // same result
text.replace(/\r\n?/g, "\n");              // normalize once, then split on "\n"
```

Node `readline` over a file stream (with `crlfDelay: Infinity`) also hands you lines without the `\r`.

## Two more JavaScript details

- `.` does not match `\r`: `/a.b/.test("a\rb")` is `false`. With the `s` flag it is `true`. A pattern like `(.+)$` therefore stops before the `\r`, which is why it looks fine in a match but your trailing `\s` grabs it: `/admin\s$/m` matches `"admin\r"`.
- There is no `\R` (any newline) in JavaScript. `new RegExp("\\R", "u")` throws `SyntaxError: Invalid regular expression: /\R/u: Invalid escape`. Use `\r?\n` or `[\r\n]`.

## In Python, `$` does not know about `\r`

Python only treats `\n` as the end of a line for `$` and `re.M`. Whether it works depends on how the file was opened:

```python
t = open("w.txt").read()                 # universal newlines, \r\n becomes \n
re.findall(r"^role=(\w+)$", t, re.M)     # ['admin']

t = open("w.txt", newline="").read()     # raw, \r kept
re.findall(r"^role=(\w+)$", t, re.M)     # []
re.findall(r"^role=(\w+)\r?$", t, re.M)  # ['admin']
```

Text read with `newline=""`, from `requests` (`r.text`) or from bytes you decode yourself keeps the `\r`. `t.split("\n")` keeps it too, while `t.splitlines()` removes it:

```python
[l for l in t.split("\n") if re.fullmatch(r"role=\w+", l)]   # []
[l for l in t.splitlines() if re.fullmatch(r"role=\w+", l)]  # ['role=admin']
```

## Quick check

When a regex fails only on some files, print the line with `JSON.stringify(line)` in JavaScript or `repr(line)` in Python. A trailing `\r` shows up immediately. Then either normalize the text once (`\r\n` to `\n`) or split with `\r?\n`, and the original pattern works unchanged.

To check what `^`, `$` and `.` match with and without the `m` and `s` flags before you put a pattern in code, the [regex tester](https://coldwa.st/regex-tester) on coldwa.st highlights each match and capture group as you type the flags. One caveat it shares with every browser tool: a textarea turns pasted `\r\n` into `\n`, so test the `\r` case itself in Node or Python as above. The `\b` and `\w` limits with accented letters are covered in [Why \b and \w fail on accented letters in JavaScript](https://dev.to/ricco020/javascript-regex-b-and-w-break-on-cafe-naive-and-ellada-the-u-flag-does-not-fix-it-5578).
