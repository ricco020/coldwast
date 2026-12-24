# Why systemd stops restarting a failing service

**Suggested tags:** linux, systemd, devops, beginners

A service can have `Restart=on-failure` and still stop restarting. If `systemctl status myapp.service` reports that the start request was repeated too quickly, check the unit's start rate limit before changing the restart policy.

## A concrete example

Add these settings to the appropriate sections of your existing unit:

```ini
[Unit]
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
Restart=on-failure
RestartSec=5
```

`Restart=on-failure` requests a restart for failures, while `RestartSec=5` inserts a five-second delay. The two settings in `[Unit]` allow up to five starts in a 300-second interval. If another start is requested before the rate limit permits it, systemd refuses that attempt. Manual starts also count, so earlier starts can cause the limit to be reached sooner than expected. A service that runs long enough between failures may never reach this limit.

## Where the default limit comes from

If the unit sets nothing, systemd uses `DefaultStartLimitIntervalSec=10s` and `DefaultStartLimitBurst=5` from `/etc/systemd/system.conf`: five starts within ten seconds. With `RestartSec=100ms` (the default), a service that crashes instantly burns through that budget in well under a second, which is why the error often appears right after deploying a broken build.

Two commands show what systemd is actually applying:

```sh
systemctl show myapp.service -p StartLimitIntervalUSec -p StartLimitBurst -p NRestarts
systemd-analyze verify /etc/systemd/system/myapp.service
```

`NRestarts` counts the automatic restarts triggered by `Restart=`. `systemd-analyze verify` catches settings placed in the wrong section: `StartLimitIntervalSec` and `StartLimitBurst` belong in `[Unit]`, and older guides that put `StartLimitInterval` under `[Service]` rely on a compatibility alias.

A useful rule: make `StartLimitIntervalSec` larger than `StartLimitBurst` multiplied by `RestartSec`. With the example above, five restarts spaced five seconds apart take 25 seconds, so a 300-second window really does stop a crash loop instead of letting it run forever.

## Recover without hiding the cause

First inspect the service and its logs:

```sh
systemctl status myapp.service
journalctl -u myapp.service -b --no-pager
```

Fix the underlying failure, then clear the failed state and rate counter before starting again:

```sh
sudo systemctl reset-failed myapp.service
sudo systemctl start myapp.service
```

If you edited the unit file, run `sudo systemctl daemon-reload` before starting it. Clearing the counter does not repair the application: if it keeps failing, the limit can be reached again.

For a starting point, the [systemd service generator](https://coldwa.st/systemd-service-generator.html) lets you build and review a unit in the browser. Review the generated paths, user and sandbox settings before installing it. Disclosure: the site contains hosting affiliate links.

Sources: [systemd.unit: start rate limiting](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html), [systemd.service: restart behavior](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html), [systemctl: reset-failed](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).
publie https://dev.to/ricco020/why-systemd-stops-restarting-a-failing-service-3h0k (id 5360790) le 2026-12-24
