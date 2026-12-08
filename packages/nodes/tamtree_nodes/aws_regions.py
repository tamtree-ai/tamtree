"""The AWS regions botocore knows a service in, without importing botocore (MO6).

Node manifests and region checks need these lists at import time, and asking
boto3 for them (`Session().get_available_regions`) loads boto3 and botocore's
service models (~35 MB) into every role, including ones that never call AWS.
The lists are data botocore ships (`botocore/data/endpoints.json`), so this
reads that file. `find_spec` locates the package without running it.

It is the same answer as `get_available_regions(name)` for the commercial `aws`
partition with `allow_non_regional=False`, for any service whose endpoint
prefix is its name (`lambda`, `s3`, `sts` are). `test_aws_regions` compares the
two, so a botocore upgrade that changes the file's shape fails a test rather
than emptying a dropdown.
"""

from __future__ import annotations

import functools
import importlib.util
import json
from pathlib import Path

__all__ = ["available_regions"]

#: The services the nodes ask about. Others would need adding here, after
#: checking that their endpoint prefix is their name.
_SERVICES = ("lambda", "s3", "sts")


@functools.cache
def _regions_by_service() -> dict[str, tuple[str, ...]]:
    spec = importlib.util.find_spec("botocore")
    if spec is None or spec.origin is None:
        raise RuntimeError("botocore is not installed")
    data = json.loads((Path(spec.origin).parent / "data" / "endpoints.json").read_text())
    [partition] = [p for p in data["partitions"] if p["partition"] == "aws"]
    regions = partition["regions"]
    services = partition["services"]
    # Only what is asked for is kept: the parsed file is several MB and this
    # cache lives as long as the process.
    return {
        name: tuple(e for e in services.get(name, {}).get("endpoints", {}) if e in regions)
        for name in _SERVICES
    }


def available_regions(service: str) -> tuple[str, ...]:
    """The commercial regions botocore lists `service` in, in its order."""
    if service not in _SERVICES:
        raise ValueError(f"{service!r} is not one of {_SERVICES}")
    return _regions_by_service()[service]
