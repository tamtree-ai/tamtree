"""`python -m tamtree_vectorstore_opensearch.configure` — prepare a cluster for Tamtree.

**The adapter creates its own indexes**, mapping and all, so there is deliberately
very little to configure. What this tool does is the part the adapter cannot do
for itself: prove the cluster can serve what the adapter needs, grant a
least-privilege credential for it, and set the two index settings the adapter
leaves alone.

Four subcommands, and `all` runs them in the order that fails earliest:

- **check** — reachable, authenticated, k-NN plugin present, version and
  distribution reported, Serverless refused by endpoint shape.
- **provision** — an index template supplying shards and replicas for
  `{prefix}_*`, and (where the security plugin is installed) a role scoped to
  that pattern plus a user mapped to it.
- **verify** — the load-bearing one. It builds the **real adapter** through
  `for_connection()` and runs a full round trip with the credential Tamtree will
  use: create, index, k-NN search, BM25 search, hybrid, neighbours, fetch by id,
  delete. A missing permission surfaces here as the operation that needed it,
  rather than as a puzzling ingest failure a week later.

That last point is why `verify` exists rather than a longer permission table in
the README: an action list in a doc is a claim, and a round trip through the code
that will actually run is evidence.

Everything is idempotent — the template and role are PUTs, and `verify` cleans up
the index it created.

    python -m tamtree_vectorstore_opensearch.configure all \\
        --url https://opensearch.internal:9200 \\
        --admin-user admin --admin-password ... \\
        --app-user tamtree --app-password ...
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import uuid
from typing import TYPE_CHECKING, Any

from tamtree_plugin_sdk import Chunk

from tamtree_vectorstore_opensearch import (
    AUTH_MODES,
    OpenSearchAdapter,
    _looks_serverless,
    index_name,
)

if TYPE_CHECKING:
    from opensearchpy import AsyncOpenSearch

__all__ = ["main"]

#: The k-NN plugin's component name in `_cat/plugins`. Without it a `knn_vector`
#: mapping is refused, which is the one cluster-side prerequisite that is not
#: satisfied by simply being an OpenSearch.
KNN_COMPONENT = "opensearch-knn"

#: What the app credential needs, and no more.
#:
#: `cluster_composite_ops` is not optional-looking but is: `_bulk` and `_mget`
#: are *cluster* actions that fan out to indexes, so an index-scoped grant alone
#: refuses every write this adapter makes. `cluster_monitor` covers the `GET /`
#: the connection probe issues.
#:
#: The index grant is `indices_all` on purpose. The containment here is the
#: **pattern**, not the action list — the adapter creates, maps, writes, reads,
#: refreshes and deletes indexes under its prefix, which is very nearly the whole
#: index API, and enumerating it would produce a list that looks tighter while
#: being one OpenSearch release away from breaking.
CLUSTER_PERMISSIONS = ["cluster_monitor", "cluster_composite_ops"]
INDEX_PERMISSIONS = ["indices_all"]


class _Report:
    """Collected outcomes, so one run tells you everything that is wrong.

    Deliberately not fail-fast within a step: an operator fixing a cluster wants
    the whole list, not one error per round trip.
    """

    def __init__(self) -> None:
        self.failures: list[str] = []
        self.warnings: list[str] = []

    def ok(self, message: str) -> None:
        print(f"  ok    {message}")

    def warn(self, message: str) -> None:
        self.warnings.append(message)
        print(f"  warn  {message}")

    def fail(self, message: str) -> None:
        self.failures.append(message)
        print(f"  FAIL  {message}")

    def step(self, title: str) -> None:
        print(f"\n{title}")


def _client(url: str, user: str, password: str, args: argparse.Namespace) -> AsyncOpenSearch:
    """An admin client. Separate from the adapter's own client on purpose: this
    one carries the cluster administrator's credential, which Tamtree must never
    hold — but it must trust the same certificates, or `check` would pass on a
    cluster `verify` cannot reach.
    """
    from opensearchpy import AsyncOpenSearch

    kwargs: dict[str, Any] = {"hosts": [url], "timeout": 30, "max_retries": 2}
    # No user means a cluster with no security plugin: send no Authorization
    # header rather than an empty basic one.
    if user:
        kwargs["http_auth"] = (user, password)
    if url.startswith("https://"):
        kwargs["verify_certs"] = not args.no_verify_certs
        kwargs["ssl_show_warn"] = False
        if not args.no_verify_certs and args.ca_cert_path:
            kwargs["ca_certs"] = args.ca_cert_path
    return AsyncOpenSearch(**kwargs)


def _app_credential(args: argparse.Namespace) -> dict[str, str]:
    """The credential Tamtree itself will be given, in the shape its auth mode
    reads. Built here so `verify` exercises exactly what a connection would."""
    mode: str = args.auth_mode
    if mode == "basic":
        return {"username": args.app_user or "", "password": args.app_password or ""}
    if mode == "api_key":
        credential = {"api_key": args.api_key or ""}
        if args.header_name:
            credential["header_name"] = args.header_name
        return credential
    if mode == "none":
        return {}
    # SigV4 keys come from the standard AWS environment rather than from flags:
    # putting a secret access key in a shell command puts it in shell history.
    return {
        key: os.environ.get(key.upper(), "")
        for key in (
            "aws_access_key_id",
            "aws_secret_access_key",
            "aws_session_token",
            "aws_region_name",
        )
        if os.environ.get(key.upper())
    }


# -- check --------------------------------------------------------------------


async def check(client: AsyncOpenSearch, args: argparse.Namespace, report: _Report) -> None:
    report.step("Checking the cluster")
    url: str = args.url
    if _looks_serverless(url):
        report.fail(
            "this is an OpenSearch Serverless (aoss) endpoint, which the adapter "
            "does not support yet — use a managed domain or a self-managed cluster"
        )
        return
    try:
        info: dict[str, Any] = dict(await client.info())
    except Exception as error:
        report.fail(f"could not reach or authenticate against {url}: {error}")
        return
    version = dict(info.get("version") or {})
    report.ok(
        f"reached cluster {str(info.get('cluster_name'))!r} — "
        f"{version.get('distribution', 'elasticsearch')} {version.get('number', '?')}"
    )
    if url.startswith("https://") and args.no_verify_certs:
        report.warn(
            "certificate verification is off — fine for a test cluster, and a "
            "connection to leave in production only if you enjoy surprises"
        )
    if str(version.get("distribution", "")) != "opensearch":
        report.warn(
            "this does not report itself as OpenSearch; the adapter is only tested "
            "against OpenSearch 2.x and 3.x"
        )
    await _check_knn(client, report)


async def _check_knn(client: AsyncOpenSearch, report: _Report) -> None:
    """The one prerequisite that is not simply "it is an OpenSearch".

    A restricted `_cat/plugins` is a warning rather than a failure: Amazon
    OpenSearch Service ships k-NN and may still refuse the listing, and `verify`
    proves the capability for real by creating a `knn_vector` field.
    """
    try:
        plugins = list(await client.cat.plugins(params={"format": "json"}))
    except Exception as error:
        report.warn(f"could not list plugins ({error}) — verify will prove k-NN instead")
        return
    if any(KNN_COMPONENT in str(dict(row).get("component", "")) for row in plugins):
        report.ok(f"the {KNN_COMPONENT} plugin is installed")
    else:
        report.fail(
            f"the {KNN_COMPONENT} plugin is not installed — every index the adapter "
            "creates declares a knn_vector field and will be refused without it"
        )


# -- provision ----------------------------------------------------------------


async def provision(client: AsyncOpenSearch, args: argparse.Namespace, report: _Report) -> None:
    report.step("Provisioning")
    await _put_template(client, args, report)
    if args.auth_mode == "none":
        report.ok("no role or user to provision — the cluster has no security plugin")
        return
    if args.auth_mode != "basic" or not args.app_user:
        report.warn(
            "skipping the role and user — they are the security plugin's internal "
            "users, which only the 'basic' auth mode uses. For SigV4, grant the IAM "
            "principal es:ESHttp* on the domain instead"
        )
        return
    await _put_role_and_user(client, args, report)


async def _put_template(client: AsyncOpenSearch, args: argparse.Namespace, report: _Report) -> None:
    """Shards and replicas for `{prefix}_*` — the two settings the adapter does
    not set.

    **Settings only, never mappings.** The adapter owns the mapping (the
    `knn_vector` field, its dimension, the analyzed `text` field, the metadata
    dynamic template) and sends it on every create. A template that also carried
    mappings would be a second definition of the same thing, free to drift, and
    the failure would look like a ranking bug rather than a config one.

    One shard per index is right because there is one index per knowledge base:
    the sharding unit is already the KB. Use `--replicas 0` on a single-node
    cluster, or every index sits yellow forever with an unassignable replica.
    """
    name = f"tamtree-{args.prefix}"
    body = {
        "index_patterns": [f"{args.prefix}_*"],
        "priority": 100,
        "template": {
            "settings": {
                "index": {
                    "number_of_shards": args.shards,
                    "number_of_replicas": args.replicas,
                }
            }
        },
    }
    if args.dry_run:
        report.ok(f"would put index template {name!r} for {args.prefix}_* ({body['template']})")
        return
    try:
        await client.indices.put_index_template(name=name, body=body)
    except Exception as error:
        report.fail(f"could not put index template {name!r}: {error}")
        return
    report.ok(
        f"index template {name!r} covers {args.prefix}_* "
        f"({args.shards} shard(s), {args.replicas} replica(s))"
    )


async def _put_role_and_user(
    client: AsyncOpenSearch, args: argparse.Namespace, report: _Report
) -> None:
    """A role scoped to the prefix, and a user mapped to it.

    Two API calls rather than setting `opendistro_security_roles` on the user:
    the role mapping is the documented path and survives a user being recreated.
    """
    role = f"tamtree_{args.prefix}"
    role_body = {
        "cluster_permissions": CLUSTER_PERMISSIONS,
        "index_permissions": [
            {"index_patterns": [f"{args.prefix}_*"], "allowed_actions": INDEX_PERMISSIONS}
        ],
    }
    if args.dry_run:
        report.ok(f"would put role {role!r} scoped to {args.prefix}_*")
        report.ok(f"would put user {args.app_user!r} mapped to {role!r}")
        return
    try:
        await client.security.create_role(role=role, body=role_body)
        report.ok(f"role {role!r} grants {INDEX_PERMISSIONS} on {args.prefix}_* only")
    except Exception as error:
        report.fail(
            f"could not put role {role!r}: {error}. If this cluster has no security "
            "plugin, skip provisioning and grant access however it is secured"
        )
        return
    try:
        await client.security.create_user(
            username=args.app_user, body={"password": args.app_password}
        )
        await client.security.create_role_mapping(role=role, body={"users": [args.app_user]})
    except Exception as error:
        report.fail(f"could not put user {args.app_user!r} or its role mapping: {error}")
        return
    report.ok(f"user {args.app_user!r} is mapped to {role!r}")


# -- verify -------------------------------------------------------------------


async def verify(args: argparse.Namespace, report: _Report) -> None:
    """A full round trip through the real adapter, with the app credential.

    Every step is one thing the adapter does in production, in the order it does
    them, so a refusal names the permission that is missing by naming the
    operation that needed it. This is the check worth running after any change to
    the cluster's security config.
    """
    report.step("Verifying with the credential Tamtree will use")
    credential = _app_credential(args)
    try:
        adapter = OpenSearchAdapter().for_connection(
            params={
                "url": args.url,
                "auth_mode": args.auth_mode,
                "index_prefix": args.prefix,
                "verify_certs": not args.no_verify_certs,
                "ca_cert_path": args.ca_cert_path or "",
            },
            credential=credential,
        )
    except ValueError as error:
        report.fail(str(error))
        return

    probe = await adapter.probe(
        {
            "url": args.url,
            "auth_mode": args.auth_mode,
            "index_prefix": args.prefix,
            "verify_certs": not args.no_verify_certs,
            "ca_cert_path": args.ca_cert_path or "",
        },
        credential=credential,
    )
    if not probe.get("ok"):
        report.fail(f"connection probe: {probe.get('detail')}")
        return
    report.ok(f"connection probe — {probe.get('detail')}")

    # A throwaway tenant. Real ids are UUIDs and these are too, so the index name
    # exercised here has exactly the shape a knowledge base's would.
    workspace, kb, document = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    index = index_name(args.prefix, workspace, kb)
    try:
        await _round_trip(adapter, workspace, kb, document, report)
    finally:
        await _drop(adapter, index, report)


async def _round_trip(
    adapter: OpenSearchAdapter, workspace: str, kb: str, document: str, report: _Report
) -> None:
    chunks = [
        Chunk(
            id=str(uuid.uuid4()),
            document_id=document,
            ord=ordinal,
            text=text,
            embedding=embedding,
            metadata={"lang": "en"},
        )
        for ordinal, (text, embedding) in enumerate(
            [
                ("quarterly revenue exceeded every forecast", [1.0, 0.0, 0.0, 0.0]),
                ("the cat sat on the warm mat", [0.0, 1.0, 0.0, 0.0]),
                ("a dog barked loudly at the moon", [0.0, 0.0, 1.0, 0.0]),
            ]
        )
    ]
    steps: list[tuple[str, Any]] = []
    try:
        await adapter.ensure_collection(workspace, kb, 4)
        report.ok("create an index with a knn_vector mapping")
        await adapter.upsert(workspace, kb, chunks)
        report.ok("bulk index, and refresh so the write is immediately searchable")
        steps = [
            ("k-NN dense search", await adapter.dense_search(workspace, kb, [1.0, 0, 0, 0], 3)),
            ("BM25 keyword search", await adapter.keyword_search(workspace, kb, "revenue", 3)),
            (
                "hybrid search (fused client-side)",
                await adapter.hybrid_search(workspace, kb, "revenue", [1.0, 0, 0, 0], 3),
            ),
            (
                "metadata filter",
                await adapter.dense_search(workspace, kb, [1.0, 0, 0, 0], 3, {"lang": "en"}),
            ),
            ("neighbour expansion", await adapter.get_neighbors(workspace, kb, document, 1, 1)),
            ("fetch by chunk id", await adapter.get_chunks(workspace, kb, [chunks[0].id])),
        ]
    except Exception as error:
        report.fail(f"round trip failed: {error}")
        return
    for label, results in steps:
        if results:
            report.ok(f"{label} returned {len(results)} result(s)")
        else:
            report.fail(f"{label} returned nothing — it should have matched the seeded chunks")
    try:
        await adapter.delete(workspace, kb, document_id=document)
        report.ok("delete by document id")
    except Exception as error:
        report.fail(f"delete failed: {error}")


async def _drop(adapter: OpenSearchAdapter, index: str, report: _Report) -> None:
    """Remove the index this run created.

    Reaching for the adapter's own client rather than opening a second one: the
    public contract has no drop-index method because the platform never needs one
    — a knowledge base's index outlives every operation Tamtree performs on it.
    This module ships inside the same distribution, so the access is in-package.
    """
    try:
        client = await adapter._client()
        if await client.indices.exists(index=index):
            await client.indices.delete(index=index)
        report.ok(f"cleaned up {index}")
    except Exception as error:
        report.warn(f"could not clean up {index} ({error}) — delete it by hand")


# -- CLI ----------------------------------------------------------------------


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tamtree_vectorstore_opensearch.configure",
        description="Prepare an OpenSearch cluster for Tamtree, and prove it works.",
    )
    parser.add_argument("command", choices=["check", "provision", "verify", "all"])
    parser.add_argument("--url", required=True, help="cluster endpoint")
    parser.add_argument("--prefix", default="tt", help="index prefix (default: tt)")
    parser.add_argument(
        "--auth-mode",
        default="basic",
        choices=list(AUTH_MODES),
        help="how Tamtree will authenticate (default: basic)",
    )
    admin = parser.add_argument_group("cluster admin (check, provision)")
    admin.add_argument("--admin-user")
    admin.add_argument("--admin-password")
    app = parser.add_argument_group("the credential Tamtree will use (provision, verify)")
    app.add_argument("--app-user")
    app.add_argument("--app-password")
    app.add_argument("--api-key", help="for --auth-mode api_key")
    app.add_argument("--header-name", help="header for the API key (default: Authorization)")
    index = parser.add_argument_group("index settings the adapter does not set")
    index.add_argument("--shards", type=int, default=1)
    index.add_argument("--replicas", type=int, default=1, help="use 0 on a single-node cluster")
    tls = parser.add_argument_group("TLS — a self-managed cluster is usually behind a private CA")
    tls.add_argument("--ca-cert-path", help="PEM bundle that signed the cluster's certificate")
    tls.add_argument(
        "--no-verify-certs",
        action="store_true",
        help="skip certificate verification (test clusters only)",
    )
    parser.add_argument("--dry-run", action="store_true", help="print, do not change anything")
    return parser


async def _run(args: argparse.Namespace, report: _Report) -> None:
    needs_admin = args.command in ("check", "provision", "all")
    client = None
    if needs_admin:
        # Falling back to the app credential is right for `check`: a reader with
        # no admin account should still be able to ask "can Tamtree reach this?"
        user = args.admin_user or args.app_user or ""
        password = args.admin_password or args.app_password or ""
        client = _client(args.url, user, password, args)
    try:
        if client is not None and args.command in ("check", "all"):
            await check(client, args, report)
        if client is not None and args.command in ("provision", "all") and not report.failures:
            await provision(client, args, report)
        if args.command in ("verify", "all") and not report.failures:
            await verify(args, report)
    finally:
        if client is not None:
            await client.close()
        await _close_adapter_clients()


async def _close_adapter_clients() -> None:
    """The adapter caches one client per configuration for the life of the
    process, which is right in a server and merely untidy in a one-shot script."""
    from tamtree_vectorstore_opensearch import _CLIENTS

    for cached in list(_CLIENTS.values()):
        await cached.close()
    _CLIENTS.clear()


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    report = _Report()
    asyncio.run(_run(args, report))
    print()
    if report.failures:
        print(f"{len(report.failures)} problem(s) — this cluster is not ready:")
        for failure in report.failures:
            print(f"  - {failure}")
        return 1
    if report.warnings:
        print(f"Ready, with {len(report.warnings)} warning(s).")
    else:
        print("Ready. Create the connection in Tamtree and point a knowledge base at it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
