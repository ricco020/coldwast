<!-- publie dev.to 5376196 https://dev.to/ricco020/cron-and-timezones-tz-in-crontab-does-nothing-and-0230-jobs-on-dst-nights-cron-vs-systemd-3c32 le 2026-12-26 -->
A crontab line like `30 2 * * *` looks unambiguous until the server clock is in UTC, or until the night the clocks change. I checked both cases on Ubuntu 24.04 with the stock `cron` package (3.0pl1-184ubuntu2) and systemd 255, on a machine set to `Europe/Paris`. The man page quotes and `systemd-analyze` outputs below are copied from that machine. <!-- honesty-ok: man 5 crontab, man 8 cron et systemd-analyze calendar executes le 26/12 sur le serveur, sorties collees -->

## 1. Cron uses the clock of the machine, not yours

Debian and Ubuntu cron reads one timezone: the system one. `timedatectl` shows it on the `Time zone` line. A VPS image very often ships with `Etc/UTC`, so `0 9 * * *` written by someone in Paris fires at 10:00 Paris time in winter and 11:00 in summer.

Setting `TZ` in the crontab does not change that. From `man 5 crontab` on Ubuntu:

> It currently does not support per-user timezones. All the tasks: system's and user's will be run based on the configured timezone. Even if a user specifies the TZ environment variable in his crontab this will affect only the commands executed in the crontab, not the execution of the crontab tasks themselves.

So `TZ=America/New_York` at the top of your crontab changes what `date` prints inside the job, not when the job starts.

`CRON_TZ=` is a cronie feature (the cron of Fedora, RHEL, Rocky, Alma). On Debian and Ubuntu it is just another variable passed to the command, and silently does nothing for scheduling.

## 2. The workaround the man page itself gives

Run the job every hour and let the job check the hour in the zone you want:

```
TZ=UTC
0 * * * * [ "$(date +\%R)" = 00:00 ] && run_some_script
```

This is copied from the same man page. Note the `\%`: an unescaped `%` in a crontab command is turned into a newline, which breaks the `date` format.

The same trick works for local business hours on a UTC server:

```
TZ=Europe/Paris
0 * * * * [ "$(date +\%H)" = 09 ] && /usr/local/bin/morning-report
```

It fires at 09:00 Paris time all year, whether Paris is UTC+1 or UTC+2.

## 3. What cron does on the two daylight saving nights

If the machine itself runs in a zone with DST, `man 8 cron` on Ubuntu documents the behavior:

> If the time has moved forwards, those jobs which would have run in the time that was skipped will be run soon after the change. Conversely, if the time has moved backwards by less than 3 hours, those jobs that fall into the repeated time will not be re-run.
>
> Only jobs that run at a particular time (not specified as @hourly, nor with '*' in the hour or minute specifier) are affected.

In practice, for `30 2 * * *` in `Europe/Paris`:

- 28 March 2027, 02:00 jumps to 03:00. The 02:30 job still runs, shortly after 03:00.
- 31 October 2027, 02:00 to 03:00 happens twice. The job runs once, not twice.

But a job with a wildcard, like `*/15 2 * * *` or `30 * * * *`, is "run based on the new time immediately": on the spring night there is simply no 02:xx, so the 02:xx runs of that night do not happen.

## 4. systemd timers do it differently, and you can check it

`OnCalendar=` accepts a timezone at the end of the expression, and `systemd-analyze calendar` shows the real future runs. Here is the same 02:30 Paris schedule across the spring change:

```
$ systemd-analyze calendar --iterations=3 --base-time="2027-03-27 00:00 UTC" "*-*-* 02:30:00 Europe/Paris"
    Next elapse: Sat 2027-03-27 02:30:00 CET
   Iteration #2: Mon 2027-03-29 02:30:00 CEST
   Iteration #3: Tue 2027-03-30 02:30:00 CEST
```

Sunday 28 March is missing. 02:30 does not exist that day, and systemd does not move the run to 03:00 the way cron does. If that job is a nightly backup, you lose one night.

The autumn night:

```
$ systemd-analyze calendar --iterations=3 --base-time="2027-10-30 00:00 UTC" "*-*-* 02:30:00 Europe/Paris"
    Next elapse: Sat 2027-10-30 02:30:00 CEST
   Iteration #2: Sun 2027-10-31 02:30:00 CEST
   Iteration #3: Mon 2027-11-01 02:30:00 CET
```

One run on 31 October, at the first 02:30 (CEST), not two.

## 5. The schedule that never surprises you

Write the time in UTC, or pick an hour that DST never touches (anything outside 02:00 to 03:00 in Europe, 01:00 to 02:00 in most of the US):

```
$ systemd-analyze calendar --iterations=2 --base-time="2027-03-27 12:00 UTC" "*-*-* 02:30:00 UTC"
    Next elapse: Sun 2027-03-28 04:30:00 CEST
       (in UTC): Sun 2027-03-28 02:30:00 UTC
   Iteration #2: Mon 2027-03-29 04:30:00 CEST
       (in UTC): Mon 2027-03-29 02:30:00 UTC
```

A UTC schedule runs every 24 hours exactly. The local time shifts by one hour twice a year, which is usually what a backup or a cleanup job wants. For a job that must follow local office hours, use the explicit zone (`OnCalendar=Mon..Fri 09:00 Europe/Paris`) and keep it away from the 02:00 to 03:00 window.

If the job must not lose a run while the machine was powered off, add `Persistent=true` to the `[Timer]` section: systemd then runs the missed elapse at the next boot. It does not bring back the spring 02:30, which never existed, so the fix for that one is still the UTC schedule above.

## Quick check

1. `timedatectl` on the server: this is the clock cron uses.
2. `systemd-analyze calendar --iterations=5 "<your OnCalendar>"` shows the next runs in local time and UTC.
3. For a crontab line, the [cron expression explainer](https://coldwa.st/cron-expression) on coldwa.st translates it to plain English and lists the next runs in your browser's timezone, with the zone name shown above the list. If your browser is in Paris and the server in UTC, compare with step 1 before trusting the times.

To move a crontab job to a timer with `Persistent=true` and an explicit zone, the [systemd service generator](https://coldwa.st/systemd-service-generator) writes the `.service` unit you pair with the `.timer`.
