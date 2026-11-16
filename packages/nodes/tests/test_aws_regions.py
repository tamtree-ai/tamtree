"""MO6: the region lists read from botocore's data file match boto3's own answer.

`aws_regions` exists so a node manifest can list regions without importing boto3.
Its one obligation is to say what `get_available_regions` would; this asks boto3
directly, so a botocore upgrade that changes `endpoints.json` fails here.
"""

import subprocess
import sys

import boto3  # type: ignore[import-untyped]
import pytest
from tamtree_nodes.aws_regions import available_regions


@pytest.mark.parametrize("service", ["lambda", "s3", "sts"])
def test_the_regions_are_the_ones_boto3_lists(service: str) -> None:
    assert available_regions(service) == tuple(
        boto3.session.Session().get_available_regions(service)
    )


def test_a_service_nobody_checked_is_refused() -> None:
    with pytest.raises(ValueError):
        available_regions("ec2")


def test_importing_the_nodes_loads_no_cloud_sdk() -> None:
    probe = (
        "import sys, tamtree_nodes\n"
        "print(sorted(m for m in ('boto3', 'botocore', 'psycopg') if m in sys.modules))"
    )
    out = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, check=True
    ).stdout
    assert out.strip() == "[]"
