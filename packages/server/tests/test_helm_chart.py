"""P10.3 Helm chart render checks — SEC-D2 (pod securityContext) + SEC-H3 (TLS
at ingress) are asserted by rendering the chart, per the spec ("schema test, not
review"). Skips when `helm` is not on PATH (it is installed in CI for the P10.4
kind smoke)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

_HELM = shutil.which("helm")
_CHART = Path(__file__).resolve().parents[3] / "deploy" / "helm" / "tamtree"

pytestmark = pytest.mark.skipif(_HELM is None, reason="helm not installed")


def _template(*extra: str) -> subprocess.CompletedProcess[str]:
    assert _HELM is not None  # guarded by pytestmark
    return subprocess.run(
        [_HELM, "template", "rel", str(_CHART), *extra],
        capture_output=True,
        text=True,
    )


def test_helm_lint_passes() -> None:
    assert _HELM is not None  # guarded by pytestmark
    result = subprocess.run([_HELM, "lint", str(_CHART)], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_default_render_is_multi_node_s3() -> None:
    out = _template()
    assert out.returncode == 0, out.stderr
    # A5/§18.1: the Helm shape is multi-node on an s3:// object store.
    assert 'TAMTREE_MULTI_NODE: "true"' in out.stdout
    assert 'TAMTREE_OBJECT_STORE: "s3://' in out.stdout


def test_secd2_security_context_on_every_tamtree_pod() -> None:
    out = _template()
    # api + webhook + 3 worker pools + migrate (container + wait initContainer)
    # + namespaces job = 8 Tamtree containers, each hardened per SEC-D2.
    assert out.stdout.count("readOnlyRootFilesystem: true") == 8
    assert "runAsNonRoot: true" in out.stdout
    assert "- ALL" in out.stdout  # capabilities.drop: [ALL]


def test_worker_pools_render_expected_queues() -> None:
    out = _template()
    assert '"worker","--queues","tq-default,tq-io"' in out.stdout
    assert '"worker","--queues","tq-crew,tq-heavy"' in out.stdout
    assert '"--namespace","tamtree-system"' in out.stdout


def test_keda_scaledobject_per_worker_pool() -> None:
    out = _template()
    assert out.stdout.count("kind: ScaledObject") == 3
    assert "type: temporal" in out.stdout


def test_keda_disabled_uses_static_replicas() -> None:
    out = _template("--set", "keda.enabled=false")
    assert out.stdout.count("kind: ScaledObject") == 0


def test_sech3_ingress_requires_tls() -> None:
    out = _template("--set", "ingress.enabled=true", "--set", "ingress.tls.enabled=false")
    assert out.returncode != 0, "SEC-H3: ingress without TLS must be rejected"


def test_production_external_infra_omits_bundled_and_chart_secret() -> None:
    out = _template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "redis.enabled=false",
        "--set",
        "temporal.enabled=false",
        "--set",
        "minio.enabled=false",
        "--set",
        "externalDatabase.url=postgresql+asyncpg://u:p@db:5432/tt",
        "--set",
        "config.temporal.address=temporal-frontend:7233",
        "--set",
        "secrets.existingSecret=tamtree-prod-secrets",
    )
    assert out.returncode == 0, out.stderr
    assert "component: postgresql" not in out.stdout
    assert "component: minio" not in out.stdout
    # No chart-created secret when an existingSecret is named.
    assert "kind: Secret" not in out.stdout
    assert "name: tamtree-prod-secrets" in out.stdout
