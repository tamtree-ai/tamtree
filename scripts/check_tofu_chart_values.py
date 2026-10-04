#!/usr/bin/env python3
"""P7.1 values-contract check: render the OpenTofu chart-values module with
dummy inputs and `helm template` the result.

The managed-Kubernetes stacks generate the values they hand the Tamtree chart.
Nothing else checks that those values still fit the chart — `tofu validate`
sees a YAML string, and `helm lint` never sees the stack. So a renamed chart key
would break every EKS and GKE install and no gate would notice.

This closes that gap without a cloud account, which matters because there is
none (docs/contributing/ship-it/deployment-review.md §20). The values module is deliberately
resource-free and provider-free, so it can be applied in a temporary directory
with no credentials at all: `tofu apply` on a module that creates nothing
succeeds instantly, and `tofu output` then hands over the exact YAML a real
stack would.

Usage:  uv run python scripts/check_tofu_chart_values.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "deploy" / "tofu" / "modules" / "tamtree-chart-values"
CHART = ROOT / "deploy" / "helm" / "tamtree"

#: Stand-ins for what a real stack computes. Values are shaped like the real
#: thing — a password with no URL-hostile characters, a bucket name, a role ARN
#: — so the render exercises the same code paths.
DUMMY: dict[str, object] = {
    "domain": "tamtree.example.com",
    "db_url_owner": "postgresql+asyncpg://tamtree_owner:pw@db.example:5432/tamtree?ssl=require",
    "db_url_app": "postgresql+asyncpg://tamtree_app:pw@db.example:5432/tamtree?ssl=require",
    "db_url_engine": "postgresql+asyncpg://tamtree_engine:pw@db.example:5432/tamtree?ssl=require",
    "db_url_threads": "postgresql+asyncpg://tamtree_threads:pw@db.example:5432/tamtree?ssl=require",
    "redis_url": "redis://cache.example:6379/0",
    "bucket": "tamtree-objects-123456789012",
    "region": "eu-central-1",
    "root_key": "0" * 32,
    "jwt_secret": "1" * 32,
    "service_account_name": "tamtree",
    "temporal_address": "temporal-frontend.temporal.svc.cluster.local:7233",
}

#: The two identity shapes the stacks actually produce. They differ because the
#: application speaks S3 and nothing else: on EKS that is IRSA with no key at
#: all, and on GKE it has to be an HMAC key against GCS's S3-compatible
#: endpoint, because Workload Identity issues OAuth tokens boto3 cannot present.
#: Both have to keep rendering, and each has an invariant the other inverts.
VARIANTS: dict[str, dict[str, object]] = {
    "eks": {
        "service_account_annotations": {
            "eks.amazonaws.com/role-arn": "arn:aws:iam::123456789012:role/tamtree-app",
        },
    },
    "gke": {
        "service_account_annotations": {
            "iam.gke.io/gcp-service-account": "tamtree-app@example.iam.gserviceaccount.com",
        },
        "object_store_endpoint": "https://storage.googleapis.com",
        "object_store_access_key": "GOOG1EEXAMPLE",
        "object_store_secret_key": "s3cret",
    },
}

#: Every preset the stacks offer must accept the generated values.
PRESETS = ["small", "medium", "large"]


def _run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def render_values(tofu: str, overrides: dict[str, object]) -> str:
    """Evaluate the module with dummy inputs and return the YAML it produces."""
    variables = {**DUMMY, **overrides}

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "main.tf").write_text(
            f'module "v" {{\n  source = "{MODULE}"\n'
            + "".join(f"  {k} = var.{k}\n" for k in variables)
            + "}\n"
            + 'output "values" {\n  value     = module.v.values\n  sensitive = true\n}\n'
            + "".join(f'variable "{k}" {{ type = any }}\n' for k in variables)
        )
        (work / "terraform.tfvars.json").write_text(json.dumps(variables))

        for step in (
            [tofu, "init", "-backend=false", "-input=false"],
            [tofu, "apply", "-auto-approve", "-input=false"],
        ):
            result = _run(step, work)
            if result.returncode != 0:
                raise SystemExit(f"{' '.join(step[1:2])} failed:\n{result.stdout}{result.stderr}")

        out = _run([tofu, "output", "-raw", "values"], work)
        if out.returncode != 0:
            raise SystemExit(f"tofu output failed:\n{out.stdout}{out.stderr}")
        return out.stdout


def helm_template(helm: str, values_yaml: str, preset: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        values_file = Path(tmp) / "stack.yaml"
        values_file.write_text(values_yaml)
        result = _run(
            [
                helm,
                "template",
                "tamtree",
                str(CHART),
                "-f",
                str(CHART / f"values-{preset}.yaml"),
                "-f",
                str(values_file),
            ],
            Path(tmp),
        )
        if result.returncode != 0:
            raise SystemExit(
                f"helm template failed for preset {preset}:\n{result.stderr}\n\n"
                f"--- values the stack generated ---\n{values_yaml}"
            )
        return result.stdout


def check_invariants(manifests: str, preset: str, variant: str) -> list[str]:
    """The things that must be true of a managed-Kubernetes render, whatever
    the chart's internals look like."""
    docs = [d for d in yaml.safe_load_all(manifests) if d]
    failures = []

    kinds = {d["kind"] for d in docs}
    components = {
        d.get("metadata", {}).get("labels", {}).get("app.kubernetes.io/component") for d in docs
    }

    # Bundled infra must be off: a single-replica in-cluster Postgres is not a
    # production database, and this tier's whole premise is managed services.
    for bundled in ("postgresql", "redis", "minio"):
        if bundled in components:
            failures.append(f"[{variant}/{preset}] bundled {bundled} was rendered")

    # SEC-H3 / A5 / §18.1.
    secrets = [d for d in docs if d["kind"] == "Secret"]
    if not secrets:
        failures.append(f"[{variant}/{preset}] no Secret rendered")
    for secret in secrets:
        data = secret.get("stringData", {})
        keys = {"AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"}
        if variant == "eks":
            # The keyless posture: an AWS_* variable sits above the web identity
            # token in boto3's chain and would shadow the role.
            for key in sorted(keys & set(data)):
                failures.append(
                    f"[{variant}/{preset}] {key} present — it would shadow the IRSA role"
                )
        else:
            # GCS's S3-compatible API authenticates with an HMAC key and has no
            # keyless path at all, so the opposite must hold.
            for key in sorted(keys - set(data)):
                failures.append(f"[{variant}/{preset}] {key} missing — GCS has no keyless path")

    configmaps = [d for d in docs if d["kind"] == "ConfigMap"]
    config = {}
    for cm in configmaps:
        config.update(cm.get("data", {}))
    if config.get("TAMTREE_MULTI_NODE") != "true":
        failures.append(f"[{variant}/{preset}] TAMTREE_MULTI_NODE is not true")
    if not str(config.get("TAMTREE_OBJECT_STORE", "")).startswith("s3://"):
        failures.append(f"[{variant}/{preset}] object store is not s3://")

    if "Ingress" not in kinds:
        failures.append(f"[{variant}/{preset}] no Ingress rendered")
    for ingress in (d for d in docs if d["kind"] == "Ingress"):
        if not ingress["spec"].get("tls"):
            failures.append(f"[{variant}/{preset}] Ingress has no TLS (SEC-H3)")

    # The cloud identity must survive onto the ServiceAccount either way.
    expected = (
        "eks.amazonaws.com/role-arn" if variant == "eks" else "iam.gke.io/gcp-service-account"
    )
    for sa in (d for d in docs if d["kind"] == "ServiceAccount"):
        if expected not in sa["metadata"].get("annotations", {}):
            failures.append(f"[{variant}/{preset}] ServiceAccount lost its {expected} annotation")

    return failures


def main() -> int:
    tofu = shutil.which("tofu") or shutil.which("terraform")
    helm = shutil.which("helm")
    if tofu is None or helm is None:
        missing = "tofu/terraform" if tofu is None else "helm"
        print(f"SKIP: {missing} is not installed")
        return 0

    failures: list[str] = []

    for variant, overrides in VARIANTS.items():
        values_yaml = render_values(tofu, overrides)
        for preset in PRESETS:
            failures += check_invariants(helm_template(helm, values_yaml, preset), preset, variant)

    # The bundled-Temporal path takes a different branch through the values and
    # is the one an evaluator hits first.
    bundled = render_values(
        tofu, {**VARIANTS["eks"], "temporal_bundled": True, "temporal_address": ""}
    )
    helm_template(helm, bundled, "small")

    if failures:
        print("Chart-values contract broken:")
        for failure in failures:
            print(f"  - {failure}")
        return 1

    print(
        "OK: stack-generated values render against the chart "
        f"({'/'.join(VARIANTS)} x {', '.join(PRESETS)}, + bundled Temporal)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
