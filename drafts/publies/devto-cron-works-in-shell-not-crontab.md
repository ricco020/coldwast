---
devto_id: 5365104
url: https://dev.to/ricco020/cron-job-works-in-the-terminal-but-not-in-crontab-7-causes-and-how-to-check-each-10bb
published: 2026-12-25
link: https://coldwa.st/cron-expression.html
verified: man crontab(5) cron(8) cron 3.0pl1-184ubuntu2
---

```bash
$ ./backup.sh        # works
```
```cron
0 3 * * * ./backup.sh   # never runs, or runs and fails silently
```

When a script works in your terminal and does nothing from crontab, the cause is almost always the environment cron gives it, not the schedule. Below are the seven causes I check, in order. Facts are from the Debian/Ubuntu cron (Vixie cron 3.0pl1) man pages, `crontab(5)` and `cron(8)`. Other implementations (cronie, busybox) differ on details.

## 1. PATH is almost empty

Your login shell has a long `PATH`. Debian cron starts jobs with `PATH=/usr/bin:/bin` and `SHELL=/bin/sh`. Anything in `/usr/local/bin`, `~/.local/bin`, a Node version manager or a Python virtualenv is invisible.

Symptom in the mail or log: `node: not found`, `aws: command not found`.

Fix: use absolute paths, or set `PATH` at the top of the crontab:

```cron
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
0 3 * * * /home/deploy/bin/backup.sh
```

`crontab(5)` warns that variables are not expanded on the right side: `PATH=$HOME/bin:$PATH` is taken literally.

## 2. The working directory is your home, not the script folder

`./backup.sh`, `source .env` and relative output files resolve against `HOME`, which cron sets from `/etc/passwd`. Either `cd` first or use absolute paths:

```cron
0 3 * * * cd /srv/app && ./backup.sh
```

## 3. `%` means newline in a crontab

This one breaks perfectly valid shell commands. From `crontab(5)`: unescaped percent signs in the command are turned into newlines, and everything after the first `%` is sent to the command on standard input.

```cron
# broken: cron cuts the line at the first %
0 3 * * * tar czf /backup/site-$(date +%F).tgz /srv/site

# works
0 3 * * * tar czf /backup/site-$(date +\%F).tgz /srv/site
```

Moving the command into a script file avoids the problem entirely, since the escaping only applies to the crontab line.

## 4. It is `sh`, not `bash`

`SHELL` defaults to `/bin/sh`, which is `dash` on Debian and Ubuntu. `[[ ]]`, arrays, `source` and `{1..5}` fail there. Add a shebang to the script and call it directly, or set `SHELL=/bin/bash` in the crontab.

## 5. The last line has no newline

`cron(8)` and `crontab(5)` both say each entry must end with a newline. If the final line ends at EOF, cron considers the crontab (at least partially) broken and logs a warning. Editors usually add it, `echo -n` and some generators do not. Windows line endings (`\r\n`) in a script cause `/bin/sh^M: bad interpreter`.

## 6. Files in `/etc/cron.d` or `/etc/cron.daily` with a dot in the name

`run-parts` (used for `cron.daily`, `cron.weekly`, `cron.monthly`) and `/etc/cron.d` only accept names made of letters, digits, underscores and hyphens. `backup.sh` or `myjob.cron` is silently ignored. Rename it `backup` and check with:

```bash
run-parts --test /etc/cron.daily
```

Also remember that `/etc/cron.d` and `/etc/crontab` lines need a user field (`0 3 * * * root /usr/local/bin/backup`), and user crontabs do not.

## 7. The output goes nowhere

Cron mails output to the owner (or `MAILTO`). On a server without a mail agent, the error vanishes. Log it yourself while debugging:

```cron
0 3 * * * /home/deploy/bin/backup.sh >> /tmp/backup.log 2>&1
```

Then read `grep CRON /var/log/syslog` or `journalctl -u cron` to confirm the job was started at all. If it never appears, the problem is the schedule or the file (causes 5 and 6). If it appears and fails, the problem is the environment (causes 1 to 4).

## Reproduce cron's environment

The fastest test is to run the script with an environment close to cron's:

```bash
env -i HOME="$HOME" LOGNAME="$USER" PATH=/usr/bin:/bin SHELL=/bin/sh /bin/sh -c 'cd ~ && /home/deploy/bin/backup.sh'
```

If it fails here, it will fail in cron.

## And check the schedule itself

If the log shows the job never started, read the five fields again. `0 3 * * 1` is Monday at 03:00, not every day, and a day of month plus a day of week are combined with OR. Paste the expression into a [cron expression explainer](https://coldwa.st/cron-expression.html) to see the next run times in plain words before you wait a day to find out.

If you are moving off cron anyway, systemd timers log to the journal by default and run missed jobs with `Persistent=true`. A [systemd service generator](https://coldwa.st/systemd-service-generator.html) writes the `.service` unit, and the timer is a second short file next to it.
