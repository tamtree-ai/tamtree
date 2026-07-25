"""Client SDK smoke (DP-A/R9): kickoff a seeded flow and read its run status
through the generated Python client — proving the committed client actually
drives the `/v1` API. Runs in the e2e job against a live dev-loop instance, not
in the unit suite (it needs a running server + a seeded flow).

Usage:
    uv run --with ./clients/python python clients/smoke.py \
        --base-url http://localhost:8000 --api-key "$TAMTREE_API_KEY" --flow-id "$FLOW_ID"
"""

from __future__ import annotations

import argparse
import sys

from tamtree_client import AuthenticatedClient
from tamtree_client.api.default import (
    get_run_v1_runs_run_id_get,
    run_flow_v1_flows_flow_id_run_post,
)
from tamtree_client.models import RunDetail


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--api-key", required=True)
    parser.add_argument("--flow-id", required=True)
    args = parser.parse_args()

    client = AuthenticatedClient(base_url=args.base_url, token=args.api_key)

    started = run_flow_v1_flows_flow_id_run_post.sync(flow_id=args.flow_id, client=client)
    if not isinstance(started, RunDetail):
        print(f"client smoke: kickoff did not return a run: {started!r}", file=sys.stderr)
        return 1
    print(f"client smoke: kicked off run {started.run.id} (status {started.run.status})")

    fetched = get_run_v1_runs_run_id_get.sync(run_id=started.run.id, client=client)
    if not isinstance(fetched, RunDetail) or fetched.run.id != started.run.id:
        print(f"client smoke: could not read run status back: {fetched!r}", file=sys.stderr)
        return 1
    print(f"client smoke: read run {fetched.run.id} back (status {fetched.run.status}) — OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
