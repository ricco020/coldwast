Cron syntax does not translate one to one into systemd `OnCalendar`. Here is the mapping for the lines people migrate most often:

| crontab | OnCalendar |
|---|---|
| `*/15 * * * *` | `*:0/15` |
| `0 9 * * 1-5` | `Mon..Fri *-*-* 09:00:00` |
| `0 3 1 * *` | `*-*-01 03:00:00` |
| `@daily` | `daily` (which means `*-*-* 00:00:00`) |
| `0 */6 * * 0` | `Sun *-*-* 00/6:00:00` |

The format is `weekday year-month-day hour:minute:second`, and `*` is a wildcard. The date reads year, month, day, the reverse of the order of the cron fields.

## The rule that flips: OR versus AND

In cron, when day of month and day of week are both restricted, they combine with OR (that is the POSIX crontab specification). So `0 0 1 * 1` runs on every 1st of the month and on every Monday.

In `OnCalendar`, the weekday and the date must both match: AND. So `Mon *-*-01..07 09:00` runs only on a Monday between the 1st and the 7th, which is the first Monday of each month. Cron cannot say that without a shell test such as `[ "$(date +\%u)" = 1 ] &&` in front of the command.

The consequence for a migration: if you translate `0 0 1 * 1` into `Mon *-*-01 00:00:00`, the new timer fires only when the 1st is a Monday, a few times a year. You have silently changed the schedule. Decide which of the two meanings you really wanted.

## Check the expression before you deploy

```
systemd-analyze calendar --iterations=5 'Mon *-*-01..07 09:00'
```

It prints the normalized form and the next five elapse times, so you see exactly when the timer will fire.

## The two units a timer needs

The job and the schedule live in two files. `/etc/systemd/system/backup.service`:

```ini
[Unit]
Description=Nightly backup

[Service]
Type=oneshot
ExecStart=/usr/local/bin/backup.sh
```

`/etc/systemd/system/backup.timer`:

```ini
[Unit]
Description=Run backup daily

[Timer]
OnCalendar=daily
Persistent=true
RandomizedDelaySec=300

[Install]
WantedBy=timers.target
```

`Persistent=true` runs a missed job at the next boot if the machine was off at the scheduled time, something plain cron does not do (anacron exists for that). `RandomizedDelaySec=300` adds a random delay of up to five minutes, useful when many machines share the same schedule. Then:

```
systemctl daemon-reload
systemctl enable --now backup.timer
systemctl list-timers
```

Output goes to the journal, no redirection needed: `journalctl -u backup.service`.

## Two free helpers

To read the cron line you are migrating, the [cron expression explainer](https://coldwa.st/cron-expression) says what it does in plain English, flags the OR case and lists the next 10 runs in your timezone. To write the `.service` half, the [systemd service file generator](https://coldwa.st/systemd-service-generator) builds the unit from a command and a few choices, and you add the `[Timer]` file above next to it. Both run in the browser.
