"""The server's extension facade: what an application extension may import.

An application extension is first-party code that ships apart from the core and
is loaded by it at boot. It may import `tamtree_kernel`, `tamtree_plugin_sdk`
and the modules under this package, and nothing else from the server, the
engine or the packages beside them. Everything outside this package is private
to the core and can change in any commit.

Each module here re-exports or thinly wraps code that already exists; none adds
behaviour. A name is added when an extension needs it, not before. What is here
is a contract:

- adding a name is a minor change to `EXT_VERSION`;
- changing or removing one is a major change.

An extension declares the range it supports and refuses to start outside it.
This is not the plugin contract: `CONTRACTS_VERSION` is unaffected, and a
plugin still reaches the platform through `tamtree_plugin_sdk` alone.

    ext.api        the scope declaration and key context for API routes
    ext.audit      one audit row inside the caller's transaction
    ext.auth       the session's workspace context and the caller's `Authz`
    ext.db         a workspace-scoped transaction; scoping a transaction to a
                   workspace; SQL for a tenant-isolated table; the body of the
                   extension's migration environment
    ext.egress     the operator's egress policy for a tenant-supplied URL
    ext.telemetry  what a workspace span router needs from the span pipeline
    ext.temporal   the system namespace client and the queue names
"""

EXT_VERSION = "1.6.0"

__all__ = ["EXT_VERSION"]
