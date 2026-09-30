"""Which names a workspace may put on its egress allowlist (D16-H1).

The allowlist is matched by suffix and rendered verbatim into the shared egress
gateway, and that gateway runs in the control-plane namespace. So an entry is a
statement about *where a tenant's code may reach from inside our network*, and a
name that only means something inside that network — `postgres`, `10.0.0.5`,
`svc.cluster.local`, the metadata service — turns the gateway into a proxy onto
the control plane. Those are refused here, on the name, because the name is all
the save path has.

This is half of the fix, and the bypassable half: a public name can resolve to
`10.x`. The other half is the gateway refusing private *resolved* addresses,
which lives with the gateway chart (D-S0). Refusing the obvious forms still
matters — it is the difference between an attack that needs a DNS record and
one that needs a text field.

Lives in the kernel because both the save path (`code_egress_api`) and the
render path (`app_runtime_egress`) ask it, and one rule in two places is how the
two come to disagree.
"""

from __future__ import annotations

import ipaddress

__all__ = ["non_public_host_reason"]

#: Suffixes that name something inside a private network by construction.
#: `.svc` and `.cluster.local` are Kubernetes' own; `.internal` is what GCE and
#: Docker Desktop hand out; `.local`/`.localhost`/`.home.arpa`/`.lan` are
#: reserved or conventional for the local link.
_PRIVATE_SUFFIXES = (
    ".cluster.local",
    ".svc",
    ".local",
    ".localhost",
    ".internal",
    ".home.arpa",
    ".lan",
    ".intranet",
    ".corp",
)

#: Cloud metadata endpoints reachable by name rather than by address.
_METADATA_NAMES = frozenset(
    {
        "metadata",
        "metadata.google.internal",
        "metadata.goog",
        "instance-data",
        "instance-data.ec2.internal",
    }
)


def non_public_host_reason(host: str) -> str | None:
    """Why `host` may not go on an egress allowlist, or `None` if it may.

    `host` is expected already normalised (lower-case, no scheme, no path) —
    the form `build_hosts` produces. A port is tolerated and ignored.
    """
    name = host.strip().lower().rstrip(".")
    # `[::1]:8080` and `10.0.0.1:443` — strip the port so the literal is seen.
    if name.startswith("["):
        name = name[1:].split("]", 1)[0]
    elif name.count(":") == 1:
        name = name.split(":", 1)[0]
    try:
        ipaddress.ip_address(name)
    except ValueError:
        pass
    else:
        return "an IP address — list the website's domain name instead"
    if name in _METADATA_NAMES:
        return "a cloud metadata service"
    # Dot-prefixed so the suffix itself (`localhost`, `home.arpa`) matches too.
    if f".{name}".endswith(_PRIVATE_SUFFIXES):
        return "a name that only resolves inside a private network"
    if "." not in name:
        return "a single-label name, which only resolves inside a private network"
    return None
