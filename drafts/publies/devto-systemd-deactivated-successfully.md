Your script works in a terminal. As a systemd service it prints one line, then `systemctl status` shows `inactive (dead)` and the journal says:

```
cw-bg.service: Deactivated successfully.
```

No error, exit status 0, nothing running. Adding `Restart=always` makes it worse. I reproduced the three usual causes on systemd 255 (Ubuntu 24.04) with `systemd-run`, so every output below is real.

## The test scripts

`ok.sh` does its job and exits 0:

```bash
#!/bin/bash
echo "run $(date +%T)"
exit 0
```

`bg.sh` starts its real work in the background and returns, the way a lot of "start" scripts and `nohup ... &` wrappers do:

```bash
#!/bin/bash
sleep 300 &
echo "launched bg pid $!"
```

## Cause 1: the script backgrounds its work, and systemd kills it

```
sudo systemd-run --unit=cw-bg /tmp/sdtest/bg.sh
```

Journal:

```
Started cw-bg.service - /tmp/sdtest/bg.sh.
launched bg pid 279284
cw-bg.service: Deactivated successfully.
```

Eight seconds later the `sleep 300` was gone. With the default `Type=simple`, the main process is `bg.sh`. When it exits, the unit is finished, and the default `KillMode=control-group` kills every process left in the unit's cgroup. Your background job did start, it just did not survive its parent.

Three ways out, from best to worst:

1. **Run the program in the foreground.** Drop the `&`, drop `nohup`, and `exec` the real binary as the last line (`exec /usr/bin/myapp`). systemd is the supervisor now. This is the right fix in nearly every case.
2. **`Type=forking`** if the program really daemonizes itself. Same script, one property changed:

   ```
   sudo systemd-run --unit=cw-fork -p Type=forking /tmp/sdtest/bg.sh
   ```

   ```
   MainPID=280013 ActiveState=active SubState=running
   ```

   systemd waited for `bg.sh` to exit and adopted the leftover `sleep` (PID 280013) as the main process. For a real daemon, set `PIDFile=` so it does not have to guess.
3. **`KillMode=process`** keeps the child alive, but look at what you get:

   ```
   cw-bgk.service: Deactivated successfully.
   cw-bgk.service: Unit process 279293 (bg.sh) remains running after unit stopped.
   ```

   The unit is `inactive (dead)` while the process runs. `systemctl stop` will not touch it, and the next start runs a second copy next to it. Avoid it.

## Cause 2: it is a one-shot task, and it simply finished

If the script is supposed to run once (mount something, set a sysctl, warm a cache), "dead" after success is correct. Tell systemd so:

```ini
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/local/bin/setup.sh
```

With `RemainAfterExit=yes` the unit shows the state people expect:

```
ActiveState=active SubState=exited Result=success
```

Careful: `RemainAfterExit=yes` on `bg.sh` also kept the background `sleep` alive (its cgroup was still under `cw-bgr.service`), but that is a side effect, not supervision. If that process crashes, systemd will not notice.

## Cause 3: Restart=always on a script that exits 0

This is the one that turns "dead" into "failed":

```
sudo systemd-run --unit=cw-ok2 -p Restart=always -p RestartSec=1 /tmp/sdtest/ok.sh
```

```
run 16:39:39
cw-ok2.service: Deactivated successfully.
cw-ok2.service: Scheduled restart job, restart counter is at 5.
cw-ok2.service: Start request repeated too quickly.
cw-ok2.service: Failed with result 'start-limit-hit'.
```

The defaults are `StartLimitIntervalSec=10s` and `StartLimitBurst=5`. A script that exits at once with `RestartSec=1` starts five times in under ten seconds and systemd gives up. With `RestartSec=3` the same script kept looping (`NRestarts=4` after 14 s, `SubState=auto-restart`), which hides the bug instead of fixing it.

And `Restart=on-failure` does nothing here: exit 0 is a success, so `cw-ok` just stayed `inactive (dead)` with `NRestarts=0`.

If you want "run this every N minutes", that is a timer, not a restart loop. If the program is meant to stay up, the fix is cause 1: something in it returns too early.

## Quick check

```
systemctl show myapp -p Type,ActiveState,SubState,Result,ExecMainStatus,NRestarts
journalctl -u myapp -o cat -n 20
```

- `Result=success`, `ExecMainStatus=0`, `dead`: your main process returned. Look for `&`, `nohup`, `daemon`, `--fork`, `-d` in the command.
- `Result=start-limit-hit`: a restart loop on something that exits fast. Read the very first run in the journal, not the last.
- `remains running after unit stopped`: someone set `KillMode=process`.

If you would rather not assemble the unit file by hand, the [systemd service generator](https://coldwa.st/systemd-service-generator) on coldwa.st writes it with `Type`, `Restart` and `RestartSec` filled in, and the start limit note above is covered in more detail in [Why systemd stops restarting a failing service](https://dev.to/ricco020/why-systemd-stops-restarting-a-failing-service-3h0k).
