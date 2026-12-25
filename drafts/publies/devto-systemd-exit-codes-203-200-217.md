---
devto_id: 5365117
url: https://dev.to/ricco020/systemd-status203exec-200chdir-217user-what-each-code-means-and-the-fix-5272
published: 2026-12-25
link: https://coldwa.st/systemd-service-generator.html
verified: systemd 255.4-1ubuntu8.18, systemd-run reproductions
---

`systemctl status` gives you a number before it gives you an explanation:

```
Main process exited, code=exited, status=203/EXEC
```

Numbers 200 and up are not your program's exit code. They are set by systemd itself when it fails to prepare or start the process, before your code runs. The full table is in `man systemd.exec`, section "Process Exit Codes". These are the ones I hit most, each reproduced on systemd 255 (Ubuntu 24.04) with a throwaway `systemd-run` unit. The journal lines below are copied from those runs.

## 200/CHDIR: WorkingDirectory does not exist

```bash
sudo systemd-run --wait -p WorkingDirectory=/nope /bin/true
```
```
Changing to the requested working directory failed: No such file or directory
Main process exited, code=exited, status=200/CHDIR
```

The directory is missing, or the service user cannot enter it. The same 200/CHDIR came back with `User=nobody` and `WorkingDirectory=/root`, where the directory exists but `nobody` has no permission on it. Fix the path, or prefix it with `-` (`WorkingDirectory=-/srv/app`) if a missing directory should be ignored.

## 203/EXEC: the binary could not be executed

Three common causes:

1. `ExecStart` is not an absolute path or points to a file that does not exist.
2. The file is not executable (`chmod +x`), or the service user cannot read it.
3. The script has Windows line endings. The kernel looks for an interpreter literally named `/bin/sh\r`, which does not exist:

```
Failed to execute /tmp/cwd/crlf.sh: No such file or directory
Main process exited, code=exited, status=203/EXEC
```

"No such file or directory" while `ls` shows the file is the giveaway for the third case. `file script.sh` prints `with CRLF line terminators`, and `sed -i 's/\r$//' script.sh` fixes it. A missing shebang line gives an `Exec format error` instead.

## 217/USER: the User= account does not exist

```bash
sudo systemd-run --wait -p User=nosuchuser /bin/true
```
```
Main process exited, code=exited, status=217/USER
```

Usually a typo, or a unit copied from another machine where the app user was created by hand. Create it (`useradd --system --no-create-home app`) or use `DynamicUser=yes` if the service needs no fixed identity. 216/GROUP is the same failure for `Group=`.

## 209/STDOUT and 226/NAMESPACE

209 means systemd could not set up standard output, often because `StandardOutput=file:/path` points to a directory that does not exist. 226 comes from sandboxing options such as `ReadWritePaths=` or `ProtectHome=` naming a path that is missing, or from a kernel or container that does not allow the namespace.

## Everything below 200 is your program

`status=1/FAILURE` or `status=2/INVALIDARGUMENT` is just exit code 1 or 2 returned by your process. systemd only adds the name. Read the program's own output:

```bash
journalctl -u myapp -n 50 --no-pager
```

## The order I check things

```bash
systemctl status myapp            # which code
journalctl -u myapp -n 30         # the line just before "Main process exited"
systemd-analyze verify /etc/systemd/system/myapp.service
sudo -u app /path/to/binary       # run it as the service user, by hand
```

`systemd-analyze verify` catches unknown directives and relative paths in the unit file before you start it. Remember `systemctl daemon-reload` after each edit, or systemd keeps running the old unit.

Most of these codes come from a unit written by hand with one wrong path or user. A [systemd service file generator](https://coldwa.st/systemd-service-generator.html) fills `ExecStart`, `User`, `WorkingDirectory` and the restart settings from a form, so you start from a unit that is at least consistent.
