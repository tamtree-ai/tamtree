"""P10.3 Helm chart render checks — SEC-D2 (pod securityContext) + SEC-H3 (TLS
at ingress) are asserted by rendering the chart, per the spec ("schema test, not
review"). Skips when `helm` is not on PATH (it is installed in CI for the P10.4
kind smoke)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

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
    # + provision-roles + namespaces job = 9 Tamtree containers, each hardened
    # per SEC-D2.
    assert out.stdout.count("readOnlyRootFilesystem: true") == 9
    assert "runAsNonRoot: true" in out.stdout
    assert "- ALL" in out.stdout  # capabilities.drop: [ALL]


def test_secc1_runtime_urls_are_non_owner_roles() -> None:
    # SEC-C1: the api/worker must connect as non-owner NOBYPASSRLS roles so RLS
    # enforces. The owner (`tamtree:`) may appear only on the admin URL.
    out = _template()
    assert out.returncode == 0, out.stderr
    assert 'TAMTREE_DATABASE_URL_RUNTIME: "postgresql+asyncpg://tamtree_app:' in out.stdout
    assert 'TAMTREE_ENGINE_DATABASE_URL: "postgresql+asyncpg://tamtree_engine:' in out.stdout
    # A provision-roles Job mints the runtime-role logins after migrate.
    assert "component: provision-roles" in out.stdout


def test_secc1_runtime_urls_from_existing_secret_keys() -> None:
    # With an existingSecret the chart renders no Secret, so the operator must
    # supply the runtime URL keys — the deployments consume them via envFrom.
    out = _template("--set", "secrets.existingSecret=tamtree-prod")
    assert out.returncode == 0, out.stderr
    assert "kind: Secret" not in out.stdout
    assert "name: tamtree-prod" in out.stdout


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


def test_plugin_set_hash_annotation_on_every_tamtree_deployment() -> None:
    """H12/O2: the annotation is what makes `helm upgrade --set
    plugins.setHash=<hash>` a rolling update per Deployment — Kubernetes' own
    drain-and-replace, with no controller of ours involved."""
    out = _template()
    assert out.returncode == 0, out.stderr
    # api + webhook + 3 worker pools. Jobs are not rolled and carry none.
    assert out.stdout.count("tamtree.dev/plugin-set-hash:") == 5
    assert 'tamtree.dev/plugin-set-hash: "none"' in out.stdout


def test_plugin_set_hash_annotation_changes_with_the_value() -> None:
    out = _template("--set", "plugins.setHash=deadbeefcafe")
    assert out.returncode == 0, out.stderr
    assert out.stdout.count('tamtree.dev/plugin-set-hash: "deadbeefcafe"') == 5
    assert 'tamtree.dev/plugin-set-hash: "none"' not in out.stdout


def test_operator_pod_annotations_still_merge() -> None:
    out = _template("--set", "podAnnotations.example\\.com/team=platform")
    assert out.returncode == 0, out.stderr
    assert out.stdout.count("example.com/team: platform") == 5
    assert out.stdout.count("tamtree.dev/plugin-set-hash:") == 5


# --- P4.3: kube-prometheus-stack integration --------------------------------
# The chart integrates with an operator that may not be installed. Both toggles
# are gated on the CRDs existing, so the interesting cases are the four corners
# of (toggle on/off) x (CRDs present/absent) — and specifically that "on"
# without the CRDs is silent rather than a failed install.

_CRD = ("--api-versions", "monitoring.coreos.com/v1")
_ON = (
    "--set",
    "metrics.serviceMonitor.enabled=true",
    "--set",
    "metrics.prometheusRule.enabled=true",
)


def test_monitors_are_absent_by_default() -> None:
    out = _template(*_CRD).stdout
    assert "kind: ServiceMonitor" not in out
    assert "kind: PrometheusRule" not in out


def test_monitors_render_when_enabled_and_the_crds_exist() -> None:
    out = _template(*_ON, *_CRD).stdout
    assert "kind: ServiceMonitor" in out
    assert "kind: PrometheusRule" in out


def test_enabling_monitors_without_the_crds_installs_cleanly() -> None:
    """The gate that matters: a cluster with no Prometheus Operator must still
    install. Without the CRD check this raises instead of rendering nothing."""
    result = _template(*_ON)
    assert result.returncode == 0, result.stderr
    assert "kind: ServiceMonitor" not in result.stdout
    assert "kind: PrometheusRule" not in result.stdout


def test_the_worker_podmonitor_follows_the_metrics_port() -> None:
    """prometheus_client registries are per process: the api's /metrics carries
    only the api's counters. The workers serve metrics only when metricsPort is
    non-zero, so a PodMonitor for them is meaningless until it is set."""
    off = _template(*_ON, *_CRD).stdout
    assert "kind: PodMonitor" not in off

    on = _template(*_ON, *_CRD, "--set", "config.metricsPort=9100").stdout
    assert "kind: PodMonitor" in on


def test_prometheus_rules_are_embedded_from_the_shared_file() -> None:
    """The Compose profile and the chart ship the SAME rules; make
    monitoring-sync-check keeps the chart's mirror honest."""
    out = _template(*_ON, *_CRD).stdout
    assert "TamtreeApiDown" in out
    assert "tamtree-availability" in out


# --- P5.1 sizing presets ----------------------------------------------------
# The presets are values files, so the only way they can be wrong is by
# rendering wrong. Each is asserted against the band it claims, not just for
# "does it parse".

_PRESETS = ("values-small.yaml", "values-medium.yaml", "values-large.yaml")

#: Measured per-service idle RSS (MiB) from the six-container `scale` overlay.
#: docs/ops/sizing.md carries the method; the presets must never request less.
_MEASURED_IDLE_MIB = {"api": 264, "webhook": 263, "worker": 262}


def _preset(name: str, *extra: str) -> subprocess.CompletedProcess[str]:
    return _template("-f", str(_CHART / name), *extra)


@pytest.mark.parametrize("preset", _PRESETS)
def test_every_preset_renders_and_passes_schema_validation(preset: str) -> None:
    """`helm template` runs values.schema.json, so a preset that violates the
    schema fails here rather than at install time on someone's cluster."""
    out = _preset(preset)
    assert out.returncode == 0, out.stderr
    assert "kind: Deployment" in out.stdout


@pytest.mark.parametrize("preset", _PRESETS)
def test_no_preset_requests_less_memory_than_the_role_idles_at(preset: str) -> None:
    """The rule the defaults were re-derived under: a pod whose request sits
    below its own idle RSS is a first-choice eviction candidate exactly when the
    node is under pressure. A preset must not reintroduce that."""
    docs = list(yaml.safe_load_all(_preset(preset).stdout))
    seen = 0
    for doc in docs:
        if not doc or doc.get("kind") != "Deployment":
            continue
        component = doc["metadata"]["labels"]["app.kubernetes.io/component"]
        role = "worker" if component.startswith("worker-") else component
        floor = _MEASURED_IDLE_MIB.get(role)
        if floor is None:
            continue
        request = doc["spec"]["template"]["spec"]["containers"][0]["resources"]["requests"][
            "memory"
        ]
        assert request.endswith("Mi") or request.endswith("Gi"), request
        mib = int(request[:-2]) * (1024 if request.endswith("Gi") else 1)
        assert mib >= floor, f"{preset}: {component} requests {request} but idles at {floor}Mi"
        seen += 1
    assert seen == 5, f"{preset}: expected 5 Tamtree Deployments, saw {seen}"


def test_small_preset_is_self_contained_and_the_others_are_not() -> None:
    """The band difference that matters most: small bundles infra so a first
    install needs nothing external; medium and large refuse to, because a
    single-replica in-cluster Postgres is not a production database."""
    small = _preset("values-small.yaml").stdout
    assert "component: postgresql" in small
    assert "component: minio" in small

    for preset in ("values-medium.yaml", "values-large.yaml"):
        out = _preset(preset).stdout
        assert "component: postgresql" not in out, preset
        assert "component: redis" not in out, preset
        assert "component: minio" not in out, preset


def test_latency_sensitive_pools_keep_a_warm_replica_in_every_preset() -> None:
    """§6.11: only the tamtree-system batch pool may scale to zero. A cold start
    on tq-default is a user waiting for a pod to schedule."""
    for preset in _PRESETS:
        docs = list(yaml.safe_load_all(_preset(preset).stdout))
        for doc in docs:
            if not doc or doc.get("kind") != "ScaledObject":
                continue
            name = doc["metadata"]["name"]
            minimum = doc["spec"].get("minReplicaCount", 0)
            if name.endswith("-system"):
                continue
            assert minimum >= 1, f"{preset}: {name} may scale to zero"


def test_replica_counts_climb_with_the_band() -> None:
    """A preset set that does not actually differ by band is decoration."""

    def api_replicas(preset: str) -> int:
        for doc in yaml.safe_load_all(_preset(preset, "--set", "keda.enabled=false").stdout):
            if doc and doc.get("kind") == "Deployment" and doc["metadata"]["name"].endswith("-api"):
                return int(doc["spec"]["replicas"])
        raise AssertionError(f"{preset}: no api Deployment")

    small, medium, large = (api_replicas(p) for p in _PRESETS)
    assert small < medium < large, (small, medium, large)
