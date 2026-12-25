---
devto_id: 5367777
url: https://dev.to/ricco020/why-7-in-crontab-does-not-run-every-7-minutes-and-45-runs-every-15-5345
published: 2026-12-25
title: "Why */7 in crontab does not run every 7 minutes (and */45 runs every 15)"
tags: cron, linux, devops, systemd
link: https://coldwa.st/cron-expression.html
verified: systemd 255 (255.4-1ubuntu8.18) systemd-analyze calendar outputs pasted, crontab(5) Debian cron 3.0pl1, step lists computed by the coldwa.st explainer parser in Node
---

You want a job every 7 minutes, so you write `*/7 * * * *`. It runs at :00, :07, :14 ... :56, and then at :00 again. That last gap is 4 minutes, not 7. Same story with `*/45`: it fires at :00 and :45, so the gaps alternate between 45 and 15 minutes. Nothing is broken. Cron simply does not count "every N minutes" the way most people read it.

## What `*/N` actually means

`crontab(5)` defines a step as "skips of the number's value through the range". `*` in the minute field is the range 0-59, so `*/7` is the list you get by starting at 0 and adding 7 while you stay at or below 59:

```
*/7   -> 0,7,14,21,28,35,42,49,56
*/45  -> 0,45
*/25  -> 0,25,50
```

The list is rebuilt for every hour. There is no counter that carries over from 11:56 to 12:00, so the hour boundary always resets the pattern.

Steps divide evenly only when N divides 60: 1, 2, 3, 4, 5, 6, 10, 12, 15, 20, 30. Any other value gives an uneven last gap.

The hour field works the same way over 0-23. `0 */5 * * *` runs at 00:00, 05:00, 10:00, 15:00, 20:00, and then 00:00 the next day, 4 hours after the previous run. For hours, the clean values are the divisors of 24: 1, 2, 3, 4, 6, 8, 12.

## systemd timers do the same with OnCalendar

If you move the job to a systemd timer and translate the line literally, you get the same pattern. On systemd 255:

```
$ systemd-analyze calendar --iterations=10 '*-*-* *:0/7:00'
Normalized form: *-*-* *:00/7:00
    Next elapse: Fri 2026-12-25 13:07:00 CET
...
   Iteration #8: Fri 2026-12-25 13:56:00 CET
   Iteration #9: Fri 2026-12-25 14:00:00 CET
  Iteration #10: Fri 2026-12-25 14:07:00 CET
```

```
$ systemd-analyze calendar --iterations=5 '*-*-* *:0/45:00'
    Next elapse: Fri 2026-12-25 13:45:00 CET
   Iteration #2: Fri 2026-12-25 14:00:00 CET
   Iteration #3: Fri 2026-12-25 14:45:00 CET
```

One difference: systemd refuses a step that cannot fit in the field. `'*-*-* *:0/90:00'` gives `Failed to parse calendar specification '*-*-* *:0/90:00': Invalid argument`. If you want every 90 minutes, a calendar expression is the wrong tool in both cron and systemd.

## Three ways to get a real "every N minutes"

**1. Pick a step that divides 60.** If "about every 7 minutes" is fine, `*/5` or `*/10` are regular. That's the simplest fix and usually the right one.

**2. Keep cron, filter on epoch minutes.** Run every minute and let the job go ahead only when the count of minutes since 1970 is a multiple of N. Epoch minutes never reset at the hour, so the spacing is exact:

```
* * * * * [ $(( $(date +\%s) / 60 \% 7 )) -eq 0 ] && /usr/local/bin/myjob
```

The `\%` is required: in a crontab line an unescaped `%` ends the command and turns the rest into stdin. The same trick works for 90 minutes (`\% 90`) or for hours (`/ 3600 \% 5`).

**3. Use a monotonic systemd timer.** `OnUnitActiveSec=` counts from the last time the service was started, not from the clock face:

```
[Timer]
OnBootSec=7min
OnUnitActiveSec=7min

[Install]
WantedBy=timers.target
```

The spacing is 7 minutes from one start to the next, whatever the hour. The schedule drifts away from round clock times, which is usually what you wanted anyway.

## Check before you deploy

Before you put an odd step in production, look at the actual run list, not your reading of it. `systemd-analyze calendar --iterations=20 '<expr>'` shows the next runs for a timer. For a crontab line, the [coldwa.st cron expression explainer](https://coldwa.st/cron-expression.html) turns it into plain English and lists the next runs in your browser's timezone. Paste `*/7 * * * *` and you see the 4-minute gap at the top of the hour right away.
