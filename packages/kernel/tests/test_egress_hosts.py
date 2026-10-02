"""D16-H1: which names may go on a workspace's egress allowlist."""

from __future__ import annotations

import pytest
from tamtree_kernel.egress_hosts import non_public_host_reason


@pytest.mark.parametrize(
    "host",
    [
        "10.0.0.5",
        "169.254.169.254",
        "127.0.0.1:8080",
        "[::1]:443",
        "fd00::1",
        "localhost",
        "postgres",
        "temporal-frontend",
        "svc.cluster.local",
        "tamtree-api.control-plane.svc.cluster.local",
        "api.default.svc",
        "printer.local",
        "metadata.google.internal",
        "metadata",
        "home.arpa",
        "db.corp",
    ],
)
def test_a_non_public_name_is_refused(host: str) -> None:
    assert non_public_host_reason(host) is not None


@pytest.mark.parametrize(
    "host",
    ["api.example.com", "example.com", "raw.githubusercontent.com", "api.example.com:443"],
)
def test_a_public_name_is_allowed(host: str) -> None:
    assert non_public_host_reason(host) is None
