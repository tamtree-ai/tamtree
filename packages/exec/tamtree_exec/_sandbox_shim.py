"""SEC-D1's post-exec shim: apply the controls, then *become* the command.

`run_sandboxed` used to apply these controls in a `preexec_fn`, and CPython can
only honour one by `fork()`ing and running Python in the child before `exec`.
Two things are wrong with that. A `fork()` in a process with threads runs every
`pthread_atfork` handler the process has registered, in a child holding a copy
of locks nobody will ever unlock: gRPC registers such handlers, and in the App
Runtime agent — which holds gRPC channels — that race aborted the child
outright, a ~4 % SIGSEGV rate on Code steps measured on a cluster and invisible
for five sessions (external-runtime handover, sixth session). And `preexec_fn`
is what forces CPython off its `vfork()` path in the first place, so the fork it
needs is the fork that breaks it.

So the controls moved here. The parent spawns *this* module with no
`preexec_fn`, which lets CPython `vfork()` — no atfork handler runs anywhere,
measured rather than assumed — and the shim then applies the controls in a
fresh process image with no inherited state at all before `execvp()`ing the
real command. Every control lands in the same order it did inside the old
`preexec_fn`, on the process the command ends up being: `exec` replaces the
image but keeps the pid, the session, the rlimits, the credentials and the
network namespace. `setsid()` is the one that left, because the parent's
`start_new_session=True` does it in the kernel at spawn — earlier than any code
here could, and with no window in which the child shares the worker's group.

Run by *path* (`python -I -S <this file>`), never imported by the child: it has
`PYTHONPATH` cleared and no site-packages, so it must work whether or not
`tamtree_exec` is importable from wherever the parent installed it. Stdlib-only
and deliberately small — everything that can log, probe, or decide is resolved
in the parent and arrives as already-decided values.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
from typing import Any

#: Exit codes, on the shell's convention. The status pipe below is the
#: authoritative signal; these are for a human reading a log or `ps`.
EXIT_SETUP_FAILED = 126
EXIT_NOT_FOUND = 127

#: `argv[1]` when the parent is probing whether this host can unshare a netns
#: (`netns_isolation_available`) rather than running a command.
PROBE_NETNS = "--probe-netns"
#: ... and whether `lo` can then be brought up inside it
#: (`loopback_in_netns_available`) — a separate capability, `CAP_NET_ADMIN`.
PROBE_LOOPBACK = "--probe-loopback"

#: Status-pipe message kinds. The pipe exists so the parent can tell a sandbox
#: that never started from user code that ran and failed — an exit code and a
#: stderr line cannot, because user code writes both.
STATUS_SETUP = "setup"
STATUS_NOT_FOUND = "not-found"
STATUS_DENIED = "denied"
STATUS_EXEC = "exec"

#: One `os.write` under `PIPE_BUF`, so the parent never reads half a message.
_MAX_STATUS_BYTES = 1024

_CLONE_NEWNET = 0x40000000


class _SetupFailure(Exception):
    """A SEC-D1 control could not be applied. The command must not run."""

    def __init__(self, kind: str, detail: str) -> None:
        super().__init__(detail)
        self.kind = kind
        self.detail = detail


def unshare_netns() -> None:
    """Move this process into an empty network namespace (SEC-D1 network off).

    The only copy: the parent cannot call it (it would take its own networking
    with it) and probes by running this module with `--probe-netns`, so there
    is one implementation of the syscall rather than one per caller.
    """
    import ctypes
    import ctypes.util

    libc_name = ctypes.util.find_library("c")
    if libc_name is None:  # pragma: no cover - no libc means no unshare either
        raise OSError("libc not found")
    libc = ctypes.CDLL(libc_name, use_errno=True)
    try:
        unshare = libc.unshare
    except AttributeError as error:  # no such syscall (macOS)
        raise OSError("unshare is not available on this platform") from error
    if unshare(_CLONE_NEWNET) != 0:
        raise OSError(ctypes.get_errno(), "unshare(CLONE_NEWNET) failed")


def bring_up_loopback() -> None:
    """Bring `lo` up inside the *new* network namespace.

    A fresh netns arrives with a loopback interface that exists and is **down**,
    so a process in it cannot even talk to itself. That is more isolation than
    SEC-D1 asks for, and it breaks a whole class of legitimate tool: anything
    that serves its own content to its own child over `127.0.0.1` — a browser
    renderer serving a bundle, a language server, a local test harness — dies
    with `ENETUNREACH` rather than being contained.

    Bringing it up weakens nothing. The namespace still has no route, no address
    and no interface to the outside world; `lo` reaches this process tree and
    nothing else — not the host, not another tenant, not another sandboxed step.

    Runs here, after `unshare` and while still privileged. `SIOCSIFFLAGS` needs
    `CAP_NET_ADMIN` over the namespace, and because no user namespace is created
    the new netns is owned by the *initial* one — so `CAP_NET_ADMIN` on the
    worker itself. Creating the netns does **not** confer it: a container granted
    only `SYS_ADMIN` gets EPERM here and a namespace with `lo` down. The caller
    suppresses that so the step still runs isolated, and the parent's
    `loopback_in_netns_available` probe (`--probe-loopback`) turns it into a
    warning naming the missing capability (V3.5 acceptance, short-video
    renderer; ported into the shim when the `preexec_fn` path went away).
    """
    import fcntl
    import socket
    import struct

    siocgifflags, siocsifflags, iff_up = 0x8913, 0x8914, 0x1
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        request = struct.pack("16sh", b"lo", 0)
        flags = struct.unpack("16sh", fcntl.ioctl(sock.fileno(), siocgifflags, request))[1]
        fcntl.ioctl(sock.fileno(), siocsifflags, struct.pack("16sh", b"lo", flags | iff_up))
    finally:
        sock.close()


def _apply(spec: dict[str, Any]) -> None:
    """Apply the SEC-D1 controls, in the order the old `preexec_fn` applied them."""
    if spec.get("netns"):
        # The parent already probed that this host can. A refusal here is the
        # same non-fatal downgrade it was inside the `preexec_fn`: the
        # in-process defenses (audit hook, runtime permission flags) still hold
        # and the operator has been warned once.
        with contextlib.suppress(OSError):
            unshare_netns()
            # Only inside a namespace we actually created: if `unshare` failed,
            # this line is never reached, and `lo` is the *host's* — which this
            # must never touch.
            bring_up_loopback()

    import resource

    for name, soft, hard in spec.get("rlimits", []):
        limit = getattr(resource, name, None)
        if limit is None:  # pragma: no cover - platform without this rlimit
            continue
        # Platforms differ on which rlimits they honour (macOS refuses
        # RLIMIT_AS); a refused limit must not abort the whole run.
        try:
            resource.setrlimit(limit, (soft, hard))
        except (ValueError, OSError):
            continue

    credentials = spec.get("credentials")
    if credentials is not None:
        uid, gid = credentials
        try:
            # Order matters: drop supplementary groups and the GID while still
            # privileged, then the UID last — the reverse cannot be undone.
            os.setgroups([])
            os.setgid(gid)
            os.setuid(uid)
        except OSError as error:
            # Fail closed. Running the command as the process's own user is the
            # one outcome SEC-D1 does not allow.
            raise _SetupFailure(
                STATUS_SETUP, f"could not drop to uid {uid}/gid {gid}: {error}"
            ) from error


def _report(status_fd: int, kind: str, detail: str) -> None:
    """Tell the parent, on the pipe and on stderr, why there is no command."""
    if status_fd >= 0:
        message = f"{kind}\t{detail}".encode(errors="replace")[:_MAX_STATUS_BYTES]
        with contextlib.suppress(OSError):  # the parent may already be gone
            os.write(status_fd, message)
    sys.stderr.write(f"tamtree-sandbox: {detail}\n")
    sys.stderr.flush()


def main(argv: list[str]) -> int:
    if argv and argv[0] in (PROBE_NETNS, PROBE_LOOPBACK):
        try:
            unshare_netns()
            if argv[0] == PROBE_LOOPBACK:
                bring_up_loopback()
        except OSError:
            return 1
        return 0

    spec: dict[str, Any] = json.loads(argv[0])
    command = argv[1:]
    status_fd = int(spec.get("status_fd", -1))

    try:
        _apply(spec)
    except _SetupFailure as failure:
        _report(status_fd, failure.kind, failure.detail)
        return EXIT_SETUP_FAILED

    # Past this line the process is the command. Close the status pipe on exec
    # so user code never inherits a handle back to the worker; a failing exec
    # still holds it, which is how the parent hears about one.
    if status_fd >= 0:
        os.set_inheritable(status_fd, False)
    try:
        os.execvp(command[0], command)
    except FileNotFoundError:
        _report(status_fd, STATUS_NOT_FOUND, command[0])
        return EXIT_NOT_FOUND
    except PermissionError:
        _report(status_fd, STATUS_DENIED, command[0])
        return EXIT_SETUP_FAILED
    except OSError as error:
        _report(status_fd, STATUS_EXEC, f"{command[0]}: {error}")
        return EXIT_SETUP_FAILED
    return EXIT_SETUP_FAILED  # pragma: no cover - execvp either replaces us or raises


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
