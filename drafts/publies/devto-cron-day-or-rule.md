A cron line has five time fields: minute, hour, day of month, month, day of week. Most people assume all five combine with AND. That holds for minute, hour and month. Day of month and day of week follow a different rule, and it surprises nearly everyone the first time.

## The surprise

Take `0 0 1 * 1`. The intent is usually "midnight on the 1st, but only if it is a Monday". What it actually does: midnight on the 1st of every month, and midnight on every Monday as well. Four or five runs a month you never asked for.

## What the spec says

POSIX defines it explicitly in the crontab specification: "if either the month or day of month is specified as an element or list, and the day of week is also specified as an element or list, then any day matching either the month and day of month, or the day of week, shall be matched."

So when both day fields are restricted (neither is `*`), they combine with OR. The crontab(5) man page of Vixie cron and cronie gives its own example: `30 4 1,15 * 5` runs at 4:30 on the 1st and the 15th of each month, plus every Friday.

If only one of the two is restricted and the other is `*`, nothing special happens: the `*` field matches every day and you get the AND you expected.

## How to get AND: the first Monday of the month

Restrict only one day field and test the other inside the command:

```
0 9 1-7 * * [ "$(date +\%u)" = 1 ] && /path/job.sh
```

`1-7` limits the run to the first seven days of the month, and the test checks that today is a Monday (`date +%u` prints 1 for Monday). Note the escaped `\%`: inside a crontab an unescaped `%` is turned into a newline, and the command is cut at that point.

## Three other traps

- **0 and 7 both mean Sunday** in the day of week field. `0 0 * * 0` and `0 0 * * 7` are the same schedule.
- **Impossible dates never fire.** `0 0 31 2 *` asks for 31 February. The job never runs, and cron gives no error and no warning.
- **Cron uses the server's timezone**, not yours, unless your implementation supports `CRON_TZ` (cronie does). A line written for 09:00 in Paris fires at 10:00 Paris time on a server set to UTC in winter.

## Check before you deploy

Reading a line and predicting its next runs by eye is exactly where the OR rule bites. Before deploying, paste the line into this [cron expression explainer](https://coldwa.st/cron-expression): it runs in the browser, says in plain English what the line does, warns when both day fields are restricted, and lists the next 10 run times in your own timezone. The "OR trap" preset is `0 0 1 * 1`, so you can see the extra Mondays appear before your job does.
