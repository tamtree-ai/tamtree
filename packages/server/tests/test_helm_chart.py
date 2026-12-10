"""Helm chart render checks — (pod securityContext) + (TLS
at ingress) are asserted by rendering the chart, per the spec ("schema test, not
review"). Skips when `helm` is not on PATH (it is installed in CI for the
kind smoke)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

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
    # The Helm shape is multi-node on an s3:// object store.
    assert 'TAMTREE_MULTI_NODE: "true"' in out.stdout
    assert 'TAMTREE_OBJECT_STORE: "s3://' in out.stdout


def test_secd2_security_context_on_every_tamtree_pod() -> None:
    out = _template()
    # api + webhook + 3 worker pools, each now with a wait-db
    # initContainer (10) + migrate (container + init) + provision-roles
    # + namespaces job = 14 Tamtree containers, each hardened
    assert out.stdout.count("readOnlyRootFilesystem: true") == 14
    assert "runAsNonRoot: true" in out.stdout
    assert "- ALL" in out.stdout  # capabilities.drop: [ALL]


def test_secc1_runtime_urls_are_non_owner_roles() -> None:
    # The api/worker must connect as non-owner NOBYPASSRLS roles so RLS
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
    assert '"worker","--queues","tq-crew,tq-heavy,tq-tool"' in out.stdout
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
    assert out.returncode != 0, "ingress without TLS must be rejected"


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
    """The annotation is what makes `helm upgrade --set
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


# --- Kube-prometheus-stack integration --------------------------------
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


# --- Sizing presets ----------------------------------------------------
# The presets are values files, so the only way they can be wrong is by
# rendering wrong. Each is asserted against the band it claims, not just for
# "does it parse".

_PRESETS = ("values-small.yaml", "values-medium.yaml", "values-large.yaml")

#: Measured per-service idle RSS (MiB) from the six-container `scale` overlay.
#: https://docs.tamtree.io/self-hosting/size-and-cost/sizing/ carries the method; the presets must
#: never request less.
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
    """Only the tamtree-system batch pool may scale to zero. A cold start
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


# --- Disruption, spread, network posture, ephemeral disk ---------------


def _docs(*extra: str) -> list[dict[str, Any]]:
    out = _template(*extra)
    assert out.returncode == 0, out.stderr
    return [d for d in yaml.safe_load_all(out.stdout) if d]


def _kinds(kind: str, *extra: str) -> list[dict[str, Any]]:
    return [d for d in _docs(*extra) if d.get("kind") == kind]


#: Bundled infra runs upstream images with their own postures; the rules
#: apply to the Tamtree roles only.
_INFRA = {"postgresql", "redis", "temporal", "minio"}


def _app_deployments(*extra: str) -> list[dict[str, Any]]:
    return [
        d
        for d in _kinds("Deployment", *extra)
        if d["metadata"]["labels"]["app.kubernetes.io/component"] not in _INFRA
    ]


def test_the_pod_uid_matches_the_user_the_image_actually_creates() -> None:
    """`useradd --system` in deploy/docker/Dockerfile assigns uid **999**. The
    chart said 1000 until the fix, and 1000 exists in no passwd entry in the image,
    so every pod ran as a user the container did not know about. Reads still
    worked — which is exactly why the kind smoke never caught it.

    Verify against the image with:
        docker run --rm --entrypoint id tamtree:local
    """
    for doc in _app_deployments():
        spec = doc["spec"]["template"]["spec"]["securityContext"]
        assert spec["runAsUser"] == 999, doc["metadata"]["name"]
        assert spec["runAsGroup"] == 999
        assert spec["fsGroup"] == 999


def test_writable_emptydirs_are_bounded() -> None:
    """An unsized emptyDir draws on node ephemeral storage without a ceiling, so
    one pod filling it evicts every pod on the node. /tmp carries the
    code-package cache at up to 250 MB per set, so this is a real ceiling to
    hit, not a theoretical one."""
    for doc in _app_deployments():
        volumes = {v["name"]: v for v in doc["spec"]["template"]["spec"]["volumes"]}
        assert volumes["tmp"]["emptyDir"]["sizeLimit"] == "1Gi", doc["metadata"]["name"]
        assert volumes["sandbox"]["emptyDir"]["sizeLimit"] == "512Mi"


def test_no_disruption_budgets_or_policies_by_default() -> None:
    assert _kinds("PodDisruptionBudget") == []
    assert _kinds("NetworkPolicy") == []


def test_pdbs_skip_single_replica_deployments() -> None:
    """The rule that makes PDBs safe to enable: `maxUnavailable: 1` on a
    one-replica Deployment permits the eviction it was meant to prevent, and
    `minAvailable: 1` there can never be satisfied and blocks node drains
    forever. Neither is protection, so the chart renders neither."""
    on = ("--set", "podDisruptionBudget.enabled=true", "--set", "keda.enabled=false")
    # Default values: api/webhook are 2 replicas, every worker pool is 1.
    names = {d["metadata"]["name"] for d in _kinds("PodDisruptionBudget", *on)}
    assert names == {"rel-tamtree-api", "rel-tamtree-webhook"}

    # Drop api to one replica and its budget disappears with it.
    fewer = _kinds("PodDisruptionBudget", *on, "--set", "api.replicas=1")
    assert {d["metadata"]["name"] for d in fewer} == {"rel-tamtree-webhook"}


def test_worker_pdbs_follow_the_keda_floor_not_the_static_replica_count() -> None:
    """Under KEDA a worker Deployment has no static replica count to read — the
    guaranteed floor is `keda.minReplicas`, so that is what a budget can be
    written against."""
    on = ("--set", "podDisruptionBudget.enabled=true")

    def budgets(min_replicas: int) -> set[str]:
        return {
            d["metadata"]["name"]
            for d in _kinds(
                "PodDisruptionBudget",
                *on,
                "--set",
                f"workers.default.keda.minReplicas={min_replicas}",
            )
        }

    # A floor of 1 is a single guaranteed pod: no budget, for the same reason a
    # one-replica Deployment gets none.
    assert "rel-tamtree-worker-default" not in budgets(1)
    raised = {
        d["metadata"]["name"]
        for d in _kinds("PodDisruptionBudget", *on, "--set", "workers.default.keda.minReplicas=3")
    }
    assert "rel-tamtree-worker-default" in raised


def test_topology_spread_defaults_to_schedule_anyway() -> None:
    """`DoNotSchedule` on a single-zone or single-node cluster leaves pods
    Pending rather than merely unbalanced — an availability feature becoming an
    outage. ScheduleAnyway is the only safe default."""
    assert all(
        "topologySpreadConstraints" not in d["spec"]["template"]["spec"] for d in _app_deployments()
    )
    for doc in _app_deployments("--set", "topologySpread.enabled=true"):
        constraints = doc["spec"]["template"]["spec"]["topologySpreadConstraints"]
        assert len(constraints) == 1
        assert constraints[0]["whenUnsatisfiable"] == "ScheduleAnyway"
        assert constraints[0]["topologyKey"] == "topology.kubernetes.io/zone"
        # Spread this role against itself, not against every Tamtree pod.
        selector = constraints[0]["labelSelector"]["matchLabels"]
        assert (
            selector["app.kubernetes.io/component"]
            == (doc["metadata"]["labels"]["app.kubernetes.io/component"])
        )


_NP = ("--set", "networkPolicy.enabled=true")


def test_network_policy_starts_from_default_deny() -> None:
    policies = {d["metadata"]["name"]: d for d in _kinds("NetworkPolicy", *_NP)}
    deny = policies["rel-tamtree-default-deny"]
    assert sorted(deny["spec"]["policyTypes"]) == ["Egress", "Ingress"]
    # No ingress/egress keys at all: deny everything, then add exceptions.
    assert "ingress" not in deny["spec"]
    assert "egress" not in deny["spec"]
    # DNS is a precondition for every other rule, not an optional extra.
    assert "rel-tamtree-allow-dns" in policies


def test_no_rule_permits_tamtree_pods_to_reach_each_other() -> None:
    """The invariant the policy encodes: there is no east-west HTTP. Services
    coordinate through Postgres, Redis and Temporal, never by calling each
    other. The absence of a pod-to-pod rule is the design, so assert it — a
    later 'convenience' rule would silently retire the invariant."""
    for policy in _kinds("NetworkPolicy", *_NP):
        for rule in policy["spec"].get("egress", []):
            for peer in rule.get("to", []):
                selector = peer.get("podSelector")
                if not selector:
                    continue
                values = selector.get("matchExpressions", [{}])[0].get("values", [])
                assert "api" not in values and "webhook" not in values, policy["metadata"]["name"]


def test_api_internet_egress_is_allowed_by_default_and_can_be_withdrawn() -> None:
    """Corrected 2026-07-27: spec probes and `load_options` run
    author-supplied HTTP specs in the API process, so "only workers talk out" is
    no longer true. Operators using neither feature can withdraw it."""

    def egress_components(*extra: str) -> list[str]:
        for policy in _kinds("NetworkPolicy", *_NP, *extra):
            if policy["metadata"]["name"].endswith("allow-internet-egress"):
                values: list[str] = policy["spec"]["podSelector"]["matchExpressions"][0]["values"]
                return values
        raise AssertionError("no internet-egress policy")

    assert "api" in egress_components()
    assert "api" not in egress_components("--set", "networkPolicy.apiInternetEgress=false")
    # The webhook role receives; it never calls out.
    assert "webhook" not in egress_components()


def test_internet_egress_excludes_the_private_ranges_the_app_also_blocks() -> None:
    """config.egressBlockPrivate enforces this in code; the policy enforces the
    same invariant at. Both, so neither is the only thing standing there."""
    api_env = None
    for doc in _docs(*_NP):
        if doc.get("kind") == "ConfigMap" and doc["metadata"]["name"].endswith("-env"):
            api_env = doc["data"]
    assert api_env is not None and api_env["TAMTREE_EGRESS_BLOCK_PRIVATE"] == "true"

    for policy in _kinds("NetworkPolicy", *_NP):
        if not policy["metadata"]["name"].endswith("allow-internet-egress"):
            continue
        block = policy["spec"]["egress"][0]["to"][0]["ipBlock"]
        assert block["cidr"] == "0.0.0.0/0"
        assert "10.0.0.0/8" in block["except"]
        assert "192.168.0.0/16" in block["except"]


def test_bundled_infra_egress_appears_only_when_infra_is_bundled() -> None:
    bundled = {d["metadata"]["name"] for d in _kinds("NetworkPolicy", *_NP)}
    assert "rel-tamtree-allow-bundled-infra" in bundled

    external = {
        d["metadata"]["name"]
        for d in _kinds(
            "NetworkPolicy",
            *_NP,
            "--set",
            "postgresql.enabled=false",
            "--set",
            "redis.enabled=false",
            "--set",
            "temporal.enabled=false",
            "--set",
            "minio.enabled=false",
            "--set",
            "externalDatabase.url=postgresql+asyncpg://u:p@h:5432/d",
        )
    }
    assert "rel-tamtree-allow-bundled-infra" not in external


def test_the_http_roles_stay_a_fixed_pair_with_no_autoscaler() -> None:
    """The HTTP roles are a fixed replica pair: KEDA scales worker pools on
    Temporal backlog and nothing scales api or webhook, so a ScaledObject
    pointing at either would be a silent behaviour change."""
    targets = {
        d["spec"]["scaleTargetRef"]["name"]
        for d in _kinds("ScaledObject", "--set", "keda.enabled=true")
    }
    assert not any(name.endswith(("-api", "-webhook")) for name in targets), targets
    assert _kinds("HorizontalPodAutoscaler") == []


# --- (partial): bundled-MinIO credentials and image pinning ------------


def test_no_default_minio_password_and_no_plaintext_root_credential() -> None:
    """`tamtree-minio-dev` was the default root password, so every install that
    did not think about it shipped a known credential on the store holding run
    assets and step payloads. It is generated now, and read from the Secret
    rather than rendered into the Deployment."""
    out = _template().stdout
    assert "tamtree-minio-dev" not in out

    for doc in _kinds("Deployment"):
        if doc["metadata"]["labels"]["app.kubernetes.io/component"] != "minio":
            continue
        env = {e["name"]: e for e in doc["spec"]["template"]["spec"]["containers"][0]["env"]}
        for key in ("MINIO_ROOT_USER", "MINIO_ROOT_PASSWORD"):
            assert "value" not in env[key], f"{key} is rendered inline"
            assert env[key]["valueFrom"]["secretKeyRef"]["name"].endswith("-secret")


def test_an_explicit_minio_password_is_still_honoured() -> None:
    out = _template("--set", "minio.auth.rootPassword=operator-chosen-value").stdout
    assert "operator-chosen-value" in out


def test_the_bucket_job_does_not_put_credentials_on_a_command_line() -> None:
    """An argv is visible in `kubectl describe job` and in the node's process
    table, so the mc client takes its credentials through the environment:
    MC_HOST_tt is built from the Secret-backed entries by Kubernetes' $(VAR)
    expansion, never from literal values."""
    jobs = [d for d in _kinds("Job") if "minio-bucket" in d["metadata"]["name"]]
    assert jobs, "no minio-bucket Job rendered"
    for doc in jobs:
        container = doc["spec"]["template"]["spec"]["containers"][0]
        argv = " ".join(container.get("command", []) + container.get("args", []))
        assert "PASSWORD" not in argv and "@" not in argv
        env = {e["name"]: e for e in container["env"]}
        assert {"MC_USER", "MC_PASSWORD"} <= env.keys()
        assert "secretKeyRef" in env["MC_PASSWORD"]["valueFrom"]
        assert "$(MC_USER):$(MC_PASSWORD)@" in env["MC_HOST_tt"]["value"]
        assert container["args"][:2] == ["mb", "--ignore-existing"]


def test_every_bundled_infra_image_is_pinned() -> None:
    """https://docs.tamtree.io/contributing/ship-it/deployment-review/ — `:latest` in
    production is not a
    version. The pinning pass covered Compose and never came back for the
    chart, which kept two of the images that review lists."""
    for doc in _docs():
        if doc.get("kind") not in {"Deployment", "StatefulSet", "Job"}:
            continue
        for container in doc["spec"]["template"]["spec"]["containers"]:
            image = container["image"]
            assert not image.endswith(":latest"), f"{doc['metadata']['name']}: {image}"
            assert ":" in image.rsplit("/", 1)[-1], (
                f"{doc['metadata']['name']}: {image} is untagged"
            )


# --- Schema refresh + extraEnv passthrough -----------------------------


@pytest.mark.parametrize(
    "bad",
    [
        "config.deploymentProfile=hostd",  # typo in a security-relevant enum
        "config.metricsPort=99999",  # not a port
        "topologySpread.whenUnsatisfiable=Always",  # not a k8s value
        "ephemeral.tmpSizeLimit=1gigabyte",  # not a quantity
        "api.replicas=0",  # an HTTP role at zero replicas is an outage
        "keda.pollingInterval=0",
        "typoKeyThatDoesNotExist=oops",  # the root is closed
    ],
)
def test_malformed_values_fail_at_lint_not_at_runtime(bad: str) -> None:
    """A schema whose constraints never fire is decoration. Each of these used
    to pass validation and take effect as a silently-ignored (or actively wrong)
    setting."""
    assert _template("--set", bad).returncode != 0, f"schema accepted {bad}"


def test_the_root_is_closed_because_there_are_no_subcharts() -> None:
    """The usual reason to leave a chart's root open is forwarding unknown keys
    to sub-charts. This chart has none, so an
    unrecognised top-level key is always a typo — and a typo'd setting that
    silently never applies is the worst kind of configuration bug."""
    chart = json.loads((_CHART / "values.schema.json").read_text())
    assert chart["additionalProperties"] is False
    # `global` stays allowed: Helm itself defines it.
    assert "global" in chart["properties"]
    assert not (_CHART / "Chart.lock").exists()
    assert "dependencies:" not in (_CHART / "Chart.yaml").read_text()


def test_every_top_level_values_key_is_described_by_the_schema() -> None:
    """The failure mode this file exists to prevent: values.yaml grows a key,
    the schema does not, and the key is validated by nothing. With a closed root
    that would now fail loudly — this asserts the two stay in step anyway."""
    values = yaml.safe_load((_CHART / "values.yaml").read_text())
    schema = json.loads((_CHART / "values.schema.json").read_text())
    undescribed = set(values) - set(schema["properties"])
    assert not undescribed, f"values.yaml keys missing from the schema: {sorted(undescribed)}"


def test_extra_env_reaches_every_tamtree_role() -> None:
    """`templates/configmap.yaml` enumerates the settings the chart knows about,
    and that list can never be complete — the observability merge landed three
    OTEL_* variables read straight from the process environment that no chart
    value could reach. This is the escape hatch."""
    extra = _CHART.parent.parent.parent / "packages/server/tests/_helm_extra_env.yaml"
    extra.write_text(
        "extraEnv:\n"
        "  - name: OTEL_EXPORTER_OTLP_TRACES_ENDPOINT\n"
        "    value: http://collector:4318\n"
        "extraEnvFrom:\n"
        "  - secretRef:\n"
        "      name: tamtree-otel-headers\n"
    )
    try:
        deployments = _app_deployments("-f", str(extra))
        assert len(deployments) == 5
        for doc in deployments:
            container = doc["spec"]["template"]["spec"]["containers"][0]
            names = {e["name"] for e in container["env"]}
            assert "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT" in names, doc["metadata"]["name"]
            sources = [next(iter(e.values()))["name"] for e in container["envFrom"]]
            # Last wins in Kubernetes, so the operator's refs must come last.
            assert sources[-1] == "tamtree-otel-headers", sources
    finally:
        extra.unlink(missing_ok=True)


def test_no_extra_env_renders_no_env_block() -> None:
    """Empty by default must mean absent, not an empty list — an `env: []` on
    every container is noise in every diff forever. The internet-facing roles
    are the exception: they always blank the owner URL, and nothing else."""
    for doc in _app_deployments():
        container = doc["spec"]["template"]["spec"]["containers"][0]
        if doc["metadata"]["labels"]["app.kubernetes.io/component"] in {"api", "webhook"}:
            assert container["env"] == [{"name": "TAMTREE_DATABASE_URL", "value": ""}]
        else:
            assert "env" not in container


def test_a_dp_t_style_tenant_pool_validates_and_renders() -> None:
    """Coordination with the tenant-scoped pools. It adds
    per-tenant pools to this same map: a `tq-ws-{prefix}-{base}` queue set and a
    per-pool KEDA block that may scale to zero. Rendering one here is the
    written-down agreement — if the shape changes, this test fails and whoever
    changed it has to update both places rather than discover it in a
    conflict."""
    pool = (
        "--set",
        "workers.wsacme.queues=tq-ws-acme-default\\,tq-ws-acme-io",
        "--set",
        "workers.wsacme.keda.minReplicas=0",
        "--set",
        "workers.wsacme.keda.maxReplicas=5",
        "--set",
        "workers.wsacme.keda.scaleQueues[0]=tq-ws-acme-default",
        "--set",
        "workers.wsacme.keda.targetQueueSize=5",
    )
    names = {d["metadata"]["name"] for d in _kinds("Deployment", *pool)}
    assert "rel-tamtree-worker-wsacme" in names

    scaled = {d["spec"]["scaleTargetRef"]["name"]: d for d in _kinds("ScaledObject", *pool)}
    assert scaled["rel-tamtree-worker-wsacme"]["spec"].get("minReplicaCount", 0) == 0


def test_no_configmap_value_renders_in_scientific_notation() -> None:
    """Helm parses YAML numbers as float64, so an integer above ~1e6 renders as
    `1.048576e+07` unless it is piped through `int64`. pydantic then refuses it
    and the migrate Job — plus every app pod — dies at boot, so the whole chart
    fails to install. This shipped for real in the ConfigMap's
    TAMTREE_MAX_POLL_RESPONSE_BYTES and nothing caught it, because CI was
    billing-blocked. Guard the class, not the one key."""
    for doc in _kinds("ConfigMap"):
        for key, value in (doc.get("data") or {}).items():
            assert not re.search(r"\de\+\d", str(value)), (
                f"{doc['metadata']['name']}.{key} = {value} — pipe it through `int64`"
            )


def test_third_party_images_do_not_inherit_the_app_pull_policy() -> None:
    """`image.pullPolicy` describes the Tamtree image. Applying it to a
    third-party image breaks every side-loaded workflow: kind and local installs
    set `Never` for the app image they loaded by hand, and Kubernetes then
    refuses to pull anything else. That is how the temporal-namespaces Job hit
    ErrImageNeverPull, leaving the namespaces uncreated and every worker
    crash-looping on 'Namespace tamtree-runs is not found'."""
    app_images: set[str] = set()
    for doc in _kinds("Deployment"):
        if doc["metadata"]["labels"]["app.kubernetes.io/component"] not in _INFRA:
            app_images.update(c["image"] for c in doc["spec"]["template"]["spec"]["containers"])

    for doc in _docs("--set", "image.pullPolicy=Never"):
        if doc.get("kind") not in {"Deployment", "Job"}:
            continue
        spec = doc["spec"]["template"]["spec"]
        for container in spec["containers"] + spec.get("initContainers", []):
            if container["image"] in app_images:
                continue
            assert container.get("imagePullPolicy") != "Never", (
                f"{doc['metadata']['name']}/{container['name']} runs third-party "
                f"{container['image']} but inherited the app's pull policy"
            )


def test_app_pods_wait_for_bundled_postgres() -> None:
    """The app Deployments are created before the migrate hook runs, so without
    an init wait the api starts while Postgres is still coming up, fails its
    first connection and does not recover — while `/api/health` keeps returning
    200, so the pod is Ready and the rollout looks clean. Healthy and not
    working. Only for the bundled Postgres; an external one is the operator's."""
    for doc in _app_deployments():
        inits = {c["name"] for c in doc["spec"]["template"]["spec"].get("initContainers", [])}
        assert "wait-db" in inits, doc["metadata"]["name"]

    external = _app_deployments(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "externalDatabase.url=postgresql+asyncpg://u:p@h:5432/d",
    )
    for doc in external:
        assert not doc["spec"]["template"]["spec"].get("initContainers"), doc["metadata"]["name"]


# --- Keyless object-store access (IRSA / Workload Identity) ------------


def _chart_secret(*extra: str) -> dict[str, Any]:
    secrets = [d for d in _kinds("Secret", *extra) if d["metadata"]["name"].endswith("-secret")]
    assert len(secrets) == 1, [s["metadata"]["name"] for s in secrets]
    data: dict[str, Any] = secrets[0]["stringData"]
    return data


def test_no_s3_credentials_are_invented_when_there_are_none() -> None:
    """The managed-Kubernetes stacks give the app its bucket through IRSA
    on EKS and Workload Identity on GKE — a role assumed via a projected
    service-account token, with no key anywhere.

    That only works if the pod has no AWS_* environment variables, because the
    application passes nothing to boto3 and environment credentials sit ABOVE
    the web identity token in boto3's chain. Until the fix this chart emitted
    `AWS_ACCESS_KEY_ID: "tamtree"` — MinIO's default user — even with MinIO
    disabled, which did not merely fail to help: it shadowed the real identity
    and every object write would have failed with InvalidAccessKeyId.
    """
    data = _chart_secret("--set", "minio.enabled=false")
    assert "AWS_ACCESS_KEY_ID" not in data
    assert "AWS_SECRET_ACCESS_KEY" not in data


def test_bundled_minio_still_gets_its_root_credentials() -> None:
    data = _chart_secret("--set", "minio.enabled=true")
    assert data["AWS_ACCESS_KEY_ID"] == "tamtree"
    assert data["AWS_SECRET_ACCESS_KEY"]


def test_explicit_s3_credentials_win_over_everything() -> None:
    data = _chart_secret(
        "--set",
        "minio.enabled=false",
        "--set",
        "secrets.awsAccessKeyId=AKIAEXAMPLE",
        "--set",
        "secrets.awsSecretAccessKey=s3cret",
    )
    assert data["AWS_ACCESS_KEY_ID"] == "AKIAEXAMPLE"
    assert data["AWS_SECRET_ACCESS_KEY"] == "s3cret"


def test_a_half_supplied_credential_does_not_starve_bundled_minio() -> None:
    """Setting only the access key id must still leave MinIO a root password:
    its Deployment reads both keys from this Secret by secretKeyRef, and a
    missing key is a pod that never starts.
    """
    data = _chart_secret("--set", "minio.enabled=true", "--set", "secrets.awsAccessKeyId=AKIA")
    assert data["AWS_ACCESS_KEY_ID"] == "AKIA"
    assert data["AWS_SECRET_ACCESS_KEY"]


def test_service_account_annotations_reach_the_manifest() -> None:
    """How the stacks bind the pod identity: IRSA is an annotation on the
    ServiceAccount and nothing else.
    """
    sas = _kinds(
        "ServiceAccount",
        "--set",
        "serviceAccount.annotations.eks\\.amazonaws\\.com/role-arn=arn:aws:iam::1:role/x",
    )
    assert len(sas) == 1
    assert (
        sas[0]["metadata"]["annotations"]["eks.amazonaws.com/role-arn"] == "arn:aws:iam::1:role/x"
    )


# --- Scheduling priority (multi-tenant contention) ---------------------


def test_no_priority_class_is_rendered_by_default() -> None:
    """Most clusters have no PriorityClasses, and naming one that does not exist
    makes the pod unschedulable. Empty must stay empty."""
    for deployment in _app_deployments():
        assert "priorityClassName" not in deployment["spec"]["template"]["spec"]


def test_priority_class_reaches_every_role_that_takes_one() -> None:
    """The multi-tenant posture needs the control path to outrank tenant
    workers, or a full cluster evicts whatever is convenient — and if that is
    the api, every tenant is down rather than one.
    """
    by_component = {
        d["metadata"]["labels"]["app.kubernetes.io/component"]: d
        for d in _app_deployments(
            "--set",
            "api.priorityClassName=tamtree-system",
            "--set",
            "webhook.priorityClassName=tamtree-system",
            "--set",
            "workers.default.priorityClassName=tamtree-pooled",
        )
    }
    assert by_component["api"]["spec"]["template"]["spec"]["priorityClassName"] == "tamtree-system"
    assert (
        by_component["webhook"]["spec"]["template"]["spec"]["priorityClassName"] == "tamtree-system"
    )
    assert (
        by_component["worker-default"]["spec"]["template"]["spec"]["priorityClassName"]
        == "tamtree-pooled"
    )
    # A pool that was not given one must not inherit another pool's.
    assert "priorityClassName" not in by_component["worker-crew"]["spec"]["template"]["spec"]


def test_webhook_host_moves_webhooks_off_the_studio_host() -> None:
    """With `ingress.webhookHost`, `/webhook` is routed only on that host
    and the TLS block names both."""
    out = _template(
        "--set", "ingress.enabled=true", "--set", "ingress.webhookHost=hooks.example.com"
    )
    assert out.returncode == 0, out.stderr
    ingress = next(
        doc for doc in yaml.safe_load_all(out.stdout) if doc and doc.get("kind") == "Ingress"
    )
    assert ingress["spec"]["tls"][0]["hosts"] == ["tamtree.example.com", "hooks.example.com"]
    paths = {
        rule["host"]: [p["path"] for p in rule["http"]["paths"]]
        for rule in ingress["spec"]["rules"]
    }
    assert paths == {"hooks.example.com": ["/webhook"], "tamtree.example.com": ["/"]}


def test_migrations_run_before_the_new_pods_on_upgrade() -> None:
    """Pre-upgrade, so new workers never boot ahead of their schema;
    post-install, because a fresh install has no database to migrate yet."""
    out = _template()
    assert out.returncode == 0, out.stderr
    hooks = {
        doc["metadata"]["labels"]["app.kubernetes.io/component"]: doc["metadata"]["annotations"][
            "helm.sh/hook"
        ]
        for doc in yaml.safe_load_all(out.stdout)
        if doc and doc.get("kind") == "Job"
    }
    assert hooks["migrate"] == "post-install,pre-upgrade"
    assert hooks["provision-roles"] == "post-install,pre-upgrade"


def test_internet_facing_roles_get_no_owner_database_url() -> None:
    """Api and webhook run on their runtime URLs; only they blank the
    owner URL the shared Secret carries for the migrate job and the worker."""
    out = _template()
    assert out.returncode == 0, out.stderr
    blanked = {}
    for doc in yaml.safe_load_all(out.stdout):
        if not doc or doc.get("kind") != "Deployment":
            continue
        component = doc["metadata"]["labels"].get("app.kubernetes.io/component")
        env = doc["spec"]["template"]["spec"]["containers"][0].get("env") or []
        blanked[component] = {"name": "TAMTREE_DATABASE_URL", "value": ""} in env
    assert blanked["api"] and blanked["webhook"]
    assert not any(value for name, value in blanked.items() if name not in {"api", "webhook"})
