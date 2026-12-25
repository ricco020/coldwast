---
devto_id: 5366549
url: https://dev.to/ricco020/python-print-missing-from-journalctl-under-systemd-and-lost-for-good-on-systemctl-stop-25nn
published: 2026-12-25
title: "Python print() missing from journalctl under systemd, and lost for good on systemctl stop"
tags: python, linux, systemd, devops
link: https://coldwa.st/systemd-service-generator.html
verified: systemd 255 (255.4-1ubuntu8.18), Python 3.12.3, Node 22.22.2, transient units via systemd-run, journal lines pasted as printed
---

A Python service prints "started", you run `journalctl -u myapp -f`, and nothing shows up. Restart it, still nothing. Then, minutes later, a whole block of lines appears at once with the same timestamp. Or, worse, never.

Here is what happens, measured on systemd 255 with Python 3.12.3. <!-- honesty-ok: tests systemd-run reellement executes le 25/12 sur le serveur, sorties collees -->

## The test script

```python
import time
print("started")
time.sleep(4)
print("done")
```

Started as a service with `systemd-run -u cwbuf1 /usr/bin/python3 /tmp/cwenv/buf.py`, then read with `journalctl -u cwbuf1 -o short-precise`.

**2 seconds after start:** the journal has no line from the script at all.

**6 seconds after start**, once the script has exited:

```
Dec 25 10:19:52.045914 vmi3693635 python3[3683419]: started
Dec 25 10:19:52.045914 vmi3693635 python3[3683419]: done
```

Both lines carry the exact same microsecond timestamp, 4 seconds after "started" was really printed. The journal timestamps when it receives the line, not when your code ran `print()`.

## Why

When stdout is a terminal, Python flushes after every line. When stdout is anything else (a pipe, a file, the journal socket systemd connects it to), Python switches to block buffering: output sits in an 8 KB buffer until it fills up or the process exits. A service that prints a few lines per minute can stay silent for hours.

## Worse: `systemctl stop` throws the buffer away

Script that prints two lines, then sleeps:

```python
import time
print("step 1 ok")
print("step 2 ok")
time.sleep(30)
```

Started, then `systemctl stop` after 2 seconds. The whole journal for that unit:

```
Started cwkill13116.service - /usr/bin/python3 /tmp/cwenv/buf2.py.
Stopping cwkill13116.service - /usr/bin/python3 /tmp/cwenv/buf2.py...
cwkill13116.service: Deactivated successfully.
Stopped cwkill13116.service - /usr/bin/python3 /tmp/cwenv/buf2.py.
```

"step 1 ok" and "step 2 ok" are gone. `systemctl stop` sends SIGTERM, Python has no handler for it by default, the process dies without flushing, and the buffer is lost. The same happens on a crash by SIGKILL or the OOM killer. These are exactly the moments you need the last lines.

Same script, same stop, with `PYTHONUNBUFFERED=1`:

```
step 1 ok
step 2 ok
Stopping cwkill32302.service - /usr/bin/python3 /tmp/cwenv/buf2.py...
cwkill32302.service: Deactivated successfully.
```

## Fix: one line in the unit

```ini
[Service]
Environment=PYTHONUNBUFFERED=1
ExecStart=/usr/bin/python3 /opt/myapp/app.py
```

With that, the first test showed "started" at 2 seconds and "done" 4 seconds later, with real timestamps:

```
Dec 25 10:19:54.258388 vmi3693635 python3[3683754]: started
Dec 25 10:19:58.259053 vmi3693635 python3[3683754]: done
```

`python3 -u` in `ExecStart=` gave the same result (10:20:00.749 then 10:20:04.766). The environment variable is easier to keep when the command is wrapped by gunicorn, uvicorn or a shell script, because it is inherited by every Python child.

Other options, if you can not touch the unit:

- `print("...", flush=True)` on the lines that matter.
- `sys.stdout.reconfigure(line_buffering=True)` at the start of the program.
- Use `logging` with a `StreamHandler`: it flushes after each record.

## Writing to a file does not help

`StandardOutput=file:/tmp/cwenv/out.log` with the same script: after 2 seconds the file had 0 lines. Same buffering, different destination.

## Node.js is not affected the same way

The same test in Node 22 (`console.log`, then `setTimeout` 4 s):

```
Dec 25 10:20:09.075026 vmi3693635 node[3684631]: node started
Dec 25 10:20:13.146316 vmi3693635 node[3684631]: node done
```

Each line arrived when it was written, without any setting.

## Checklist for a Python service

- `Environment=PYTHONUNBUFFERED=1` in `[Service]`.
- Test it: start the service, `journalctl -u myapp -f`, and check that the first line appears before the program exits.
- Run `systemctl stop` once and check that the last lines before the stop are in the journal.

The [coldwa.st systemd service file generator](https://coldwa.st/systemd-service-generator.html) builds a Python, Node.js, Go or Java unit with `WorkingDirectory` and start limits set. When the command looks like Python (python, gunicorn, uvicorn, celery), it adds `Environment=PYTHONUNBUFFERED=1` on its own and tells you why.
