# Shared-folder mount helper

In the two-agents experiment, `workspace/shared/` in each agent's workspace is a bind mount of one
shared folder, so both agents (each in its own bubblewrap sandbox) read and write the same files.
Bind mounts need root, so a small helper does only that, and a sudo rule lets the experiment user run
it without a password.

Files in `experiments/two-agents/system/`:

| File | Installed as | Owner, mode |
|---|---|---|
| `duo-shared-mount` | `/usr/local/sbin/duo-shared-mount` | root, 0755 |
| `duo-shared-mount.conf` (template) | `/etc/duo-shared-mount.conf` | root, 0644 |
| `sudoers.d-duo-shared-mount` (template) | `/etc/sudoers.d/duo-shared-mount` | root, 0440 |
| `install-mount-helper.sh` | (run once with sudo) | |

## What the helper allows

```text
duo-shared-mount mount  SRC DST
duo-shared-mount umount DST
```

The helper reads `ROOT=` from `/etc/duo-shared-mount.conf`. It refuses to run if that file is missing,
not owned by root, group- or world-writable, has other than exactly one `ROOT=` line, or names a ROOT
that is not an existing absolute directory. The file is parsed with grep, never sourced.

After resolving both paths with `realpath -e`, it accepts only:

- source `$ROOT/runs/shared` or `$ROOT/test-runs/shared`
- target `$ROOT/(runs|test-runs)/<dir>/agents/(eko|nova)/workspace/shared`

ROOT is compared as a string prefix and never put into a regular expression. Refused paths exit with
status 3, config errors with status 4.

## Install

ROOT is the two-agents runs root, `DUO_RUNS_ROOT` (default `<repo>/runs/two-agents`):

```bash
sudo bash experiments/two-agents/system/install-mount-helper.sh "$(python3 lib/mapenv.py --get DUO_RUNS_ROOT)"
```

The script creates `ROOT/runs` and `ROOT/test-runs` as you, installs the helper, writes the conf with
the real path of ROOT, fills your user name into the sudoers rule, checks it with `visudo -cf`, and
installs it. It replaces an existing helper, conf and rule.

Check:

```bash
stat -c '%U %a %n' /usr/local/sbin/duo-shared-mount /etc/duo-shared-mount.conf /etc/sudoers.d/duo-shared-mount
sudo -n -l | grep duo-shared-mount
bash experiments/two-agents/tools/selftest.sh     # mount, sandbox visibility, refusal, umount
```

## Moving the runs

Edit the `ROOT=` line in `/etc/duo-shared-mount.conf` (as root), or rerun the install script with the new
path. No code change is needed. Only one runs root is accepted at a time.

## Uninstall

```bash
sudo rm /etc/sudoers.d/duo-shared-mount /usr/local/sbin/duo-shared-mount /etc/duo-shared-mount.conf
```

Check first that nothing is still mounted: `findmnt -l | grep workspace/shared`.
