"""D16 batch 5 — `egress_port`: this workspace's identity at the egress gateway.

The gateway (runtime repo, `deploy/charts/egress-gateway`) is one Envoy holding
every workspace's allowlist, with **one listener per workspace**, and the
listener's port is how it knows which tenant is calling. That is the whole of
the design and the reason this column exists: a shared proxy has to answer
"whose policy applies", and every answer that depends on something the *caller
sends* — a header, a hostname, a body field — is one tenant code can forge,
because tenant code runs in the pod doing the dialing. What it cannot forge is
which port its own pod's NetworkPolicy lets it open. So the gateway does not
authenticate at all, and this number is what the CNI enforces instead.

**Allocated, never chosen, and never reissued.** The column defaults to
`nextval` on a monotonic sequence, so:

* every insert gets a port without anyone remembering to allocate one — the
  admin surface's `INSERT` did not have to change, and a future writer cannot
  forget;
* the `UNIQUE` index makes two workspaces on one port a database error rather
  than a silently merged policy (the chart also refuses to render it, which is
  the same rule stated twice on purpose);
* a released workspace's port is **not** recycled. That is the property worth
  protecting: handing workspace B the port workspace A used is handing B a
  listener A's still-terminating pod may reach, which is to say handing A the
  use of B's allowlist. Monotonic allocation makes that unreachable by
  construction rather than by careful teardown ordering.

Re-requesting a runtime after a release therefore takes a *new* port rather than
the old one. That is the safe direction: a fresh identity is never anyone
else's, whereas a preserved one has to be argued about.

**Why the range stops at 32767.** Listeners live in the gateway pod, and that
pod also makes outbound connections — it is the one component permitted to. The
kernel draws their source ports from the ephemeral range, which starts at 32768
on a default Linux (`net.ipv4.ip_local_port_range`). A listener allocated inside
that range would collide with the gateway's own egress sockets, intermittently,
under load, in a way that would look like a tenant's network being flaky. So
allocation runs 15001-32767, which is **17,767 allocations per gateway** — a
capacity ceiling, and one an operator hits by sharding: a second gateway with
its own sequence, with the runtime chart pointed at it. Written down here
because a sequence that quietly runs out is a worse morning than one whose limit
was stated.

No new grant for `tamtree_engine`. The reconciler *reads* this column to render
the gateway's values and to install the workspace's chart; it never writes one,
which keeps the table's division intact — the admin surface and the sequence
decide, the reconciler observes.
"""

from alembic import op

revision = "1787864660"
down_revision = "1787778260"
branch_labels = None
depends_on = None

#: 15001 rather than 1024 to leave the low range to anything a cluster operator
#: might already be running in the control-plane namespace, and to make a port
#: seen in a NetworkPolicy or a packet capture obviously ours.
_FIRST_PORT = 15001
#: The last port below Linux's default ephemeral range. See the module docstring.
_LAST_PORT = 32767

_SEQUENCE = "workspace_runtime_egress_port_seq"


def upgrade() -> None:
    op.execute(
        f"CREATE SEQUENCE {_SEQUENCE}"
        f" START WITH {_FIRST_PORT} MINVALUE {_FIRST_PORT} MAXVALUE {_LAST_PORT} NO CYCLE"
    )
    op.execute(
        "ALTER TABLE workspace_runtimes ADD COLUMN egress_port integer NOT NULL"
        f" DEFAULT nextval('{_SEQUENCE}')"
    )
    # A constraint rather than a convention: the gateway renders two listeners
    # on one port without complaining, one shadows the other, and whichever
    # allowlist Envoy loaded second becomes both tenants' policy.
    op.execute(
        "CREATE UNIQUE INDEX workspace_runtimes_egress_port_idx ON workspace_runtimes (egress_port)"
    )
    # `tamtree_app` inserts the row, so it is the role that draws from the
    # sequence. USAGE covers `nextval` and nothing else — it cannot `setval` the
    # allocator backwards, which is the one operation that would reissue a port.
    op.execute(f"GRANT USAGE ON SEQUENCE {_SEQUENCE} TO tamtree_app")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS workspace_runtimes_egress_port_idx")
    op.execute("ALTER TABLE workspace_runtimes DROP COLUMN IF EXISTS egress_port")
    op.execute(f"DROP SEQUENCE IF EXISTS {_SEQUENCE}")
