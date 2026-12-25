---
devto_id: 5366511
url: https://dev.to/ricco020/systemd-environmentfile-export-lines-are-dropped-var-is-not-expanded-and-is-not-a-comment-2m2m
published: 2026-12-25
title: "systemd EnvironmentFile: export lines are dropped, ${VAR} is not expanded, and # is not a comment"
tags: linux, systemd, devops, sysadmin
link: https://coldwa.st/systemd-service-generator.html
verified: systemd 255 (255.4-1ubuntu8.18), transient units via systemd-run and one unit file in /run/systemd/system, outputs pasted as printed
---

Your app reads `DATABASE_URL`, works when you run it by hand, and starts with an empty variable under systemd. If the variable is in the file, systemd may have read that file differently from how your shell would.

I ran every case below on systemd 255 (Ubuntu 24.04) and pasted the output as printed. <!-- honesty-ok: tests systemd-run reellement executes le 25/12 sur le serveur, sorties collees -->

## The test file

```sh
A=hello
B=${A}/world
C="two words"
D=bar # comment
export E=exported
F='single $A'
G=trailing 
```

(`G` has a trailing space.) Loaded with `EnvironmentFile=/tmp/cwenv/app.env`, the service sees:

```
A=hello
B=${A}/world
C=two words
D=bar # comment
F=single $A
G=trailing
```

And the journal says:

```
cwenvt.service: Ignoring invalid environment assignment 'export E=exported': /tmp/cwenv/app.env
```

Four things to take from this.

### 1. `export VAR=...` lines are skipped

A `.env` file written for `source` usually has `export` in front of every line. systemd 255 does not accept that syntax: the line is ignored with a warning in the journal, and the variable never reaches your process. The unit still starts, so nothing looks wrong in `systemctl status`.

Fix: strip `export ` from the file, or keep two files. Check with:

```sh
journalctl -u myapp -b | grep -i 'invalid environment'
```

### 2. `${A}` is not expanded inside the file

`B=${A}/world` arrives as the literal string `${A}/world`. An EnvironmentFile is a list of assignments, not a shell script. If you need composed values, write them out in full, or build them in a wrapper script, or compose them on the `ExecStart=` line (see point 6).

### 3. `#` after a value is part of the value

`D=bar # comment` gives `D` the value `bar # comment`. Only lines that start with `#` or `;` are comments. A password or URL with an inline comment after it will be wrong without any error.

### 4. Quotes are removed

`C="two words"` becomes `two words` (quotes stripped, as you would hope). `F='single $A'` becomes `single $A`, which is also what you would want, but only because systemd never expands `$A` anyway, quoted or not.

The trailing space on `G` was dropped, so if a value really ends with a space, quote it.

## CRLF files

A file saved on Windows (`H=crlf\r\n`) loaded fine on 255, and the value had no trailing `\r`:

```
0000000   [   c   r   l   f   ]  \n
```

So CRLF in an EnvironmentFile was not the problem on this version. CRLF in the unit file or in the script that `ExecStart` runs is a different story (that one gives `203/EXEC`).

## A missing file stops the start

```
cwenvmiss.service: Failed to load environment files: No such file or directory
cwenvmiss.service: Failed to spawn 'start' task: No such file or directory
cwenvmiss.service: Failed with result 'resources'.
```

`systemctl start` returns 1 with "failed because of unavailable resources". If the file is optional, prefix the path with a dash:

```ini
EnvironmentFile=-/etc/myapp/optional.env
```

With the dash, the same missing file is skipped and the service runs.

## `Environment=` with a space in the value

In a unit file:

```ini
Environment=X=a b
Environment="Y=c d" Z=e
```

The journal:

```
/run/systemd/system/cwenvt.service:6: Invalid environment assignment, ignoring: b
```

and the process sees `X=[a] Y=[c d] Z=[e]`. `Environment=` splits on whitespace, so `X=a b` is two words: `X=a` and a stray `b`. Quote the whole assignment, `"X=a b"`, not just the value.

(With `systemd-run -p 'Environment=X=one two'` the same input is refused outright: `Failed to start transient service unit: Invalid environment block.`)

## 5. Nothing from your shell is inherited

This is the full environment of a service started as root on that machine:

```
LANG=C.UTF-8
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/snap/bin
USER=root
INVOCATION_ID=...
SYSTEMD_EXEC_PID=...
MEMORY_PRESSURE_WATCH=...
MEMORY_PRESSURE_WRITE=...
```

No `~/.bashrc`, no `~/.profile`, no `nvm` or `pyenv` paths, no `NODE_ENV`. If `node` lives in `~/.nvm/versions/...`, give the absolute path in `ExecStart=` or set `PATH` in `Environment=`.

`HOME` depends on `User=`. With `User=lerer` the service got `HOME=[/home/lerer] SHELL=[/bin/bash]`. With `User=nobody`, `HOME` was empty, so anything that writes to `~/.cache` or `~/.config` will fail or write to the wrong place. Set `Environment=HOME=/var/lib/myapp` or use `StateDirectory=myapp`.

## 6. `$VAR` on the ExecStart line

systemd does its own substitution on `ExecStart=`, before any shell:

```ini
Environment="Y=c d"
ExecStart=/bin/echo argv: $Y ${Y}
```

prints `argv: c d c d`. The difference is in how the value is split: `$Y` is split on whitespace into separate arguments, `${Y}` is passed as one argument. Both printed the same here because `echo` joins its arguments, but for a program that reads `argv[1]`, `$Y` gives it `c` and `${Y}` gives it `c d`. Do not trust a quick `systemd-run` test for this: `systemd-run -p Environment=X=abc /bin/echo 'braces=${X} plain=$X'` printed `braces=abc plain=$X`, so the bare form behaved differently from a unit file. Test in a real unit.

## Checklist

- No `export` in front of lines in an EnvironmentFile. Grep the journal for `Invalid environment assignment`.
- No `${OTHER}` inside the file, write the value out.
- No inline `# comments` after values.
- Optional file: `EnvironmentFile=-/path`.
- Value with a space in `Environment=`: quote the whole `"KEY=value with space"`.
- Absolute paths in `ExecStart=`, your shell `PATH` is not there.
- Check what the process really sees: `sudo cat /proc/$(systemctl show -p MainPID --value myapp)/environ | tr '\0' '\n'`.

If you would rather start from a unit that already sets `WorkingDirectory` and a start limit (`StartLimitBurst`, `StartLimitIntervalSec`) so a crash does not loop forever, the [coldwa.st systemd service file generator](https://coldwa.st/systemd-service-generator.html) builds one for Node.js, Python, Go or Java and flags the usual mistakes before you copy it. It has an EnvironmentFile field (type the path with a leading `-` if the file is optional) and quotes any `Environment=` pair that contains a space, so the `X=a b` trap above does not happen.
