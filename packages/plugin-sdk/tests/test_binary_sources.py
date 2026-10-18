"""2.6.0 / ADR 0010: a `BinaryRef` whose bytes start outside Tamtree, and the
signature that decides whether Tamtree may fetch them."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError
from tamtree_plugin_sdk import (
    BinaryRef,
    EnvelopeBinary,
    Item,
    S3Source,
    UrlSource,
    canonical_source,
    source_signature,
    source_signature_valid,
)

KEY = b"k" * 32
WS = "ws-1"
S3 = S3Source(
    kind="s3",
    bucket="renders",
    key="jobs/1/out.mp4",
    region="ap-southeast-2",
    credential_id="cred-1",
    credential_type="aws_role",
)
URL = UrlSource(
    kind="url",
    url="https://renders.s3.amazonaws.com/jobs/1/out.mp4?X-Amz-Signature=abc",
    expires_at=datetime(2026, 10, 19, 12, 0, tzinfo=UTC),
)


def _ref(
    source: UrlSource | S3Source | None, *, ref_id: str = "b1", sig: str | None = None
) -> BinaryRef:
    return BinaryRef(
        id=ref_id,
        file_name="out.mp4",
        mime_type="video/mp4",
        size_bytes=4_200_000,
        storage_key=f"ws/{WS}/runs/r1/scratch/{ref_id}",
        source=source,
        source_sig=sig,
    )


def _signed(source: UrlSource | S3Source, ref_id: str = "b1") -> BinaryRef:
    return _ref(
        source,
        ref_id=ref_id,
        sig=source_signature(key=KEY, workspace_id=WS, ref_id=ref_id, source=source),
    )


def test_a_ref_without_a_source_is_unchanged_on_the_wire() -> None:
    ref = _ref(None)
    assert ref.model_dump(exclude_none=True).keys() == {
        "id",
        "file_name",
        "mime_type",
        "size_bytes",
        "storage_key",
    }
    assert (
        BinaryRef.model_validate(
            {"id": "b", "mime_type": "a/b", "size_bytes": 1, "storage_key": "k"}
        ).source
        is None
    )


@pytest.mark.parametrize("source", [S3, URL])
def test_a_source_round_trips_through_an_item_by_its_kind(source: UrlSource | S3Source) -> None:
    item = Item.model_validate(
        {"json": {}, "binary": {"mp4": _signed(source).model_dump(mode="json")}}
    )
    ref = (item.binary or {})["mp4"]
    assert type(ref.source) is type(source)
    assert ref.source == source


def test_an_unknown_source_kind_is_refused() -> None:
    with pytest.raises(ValidationError):
        BinaryRef.model_validate(
            {
                "id": "b",
                "mime_type": "a/b",
                "size_bytes": 1,
                "storage_key": "k",
                "source": {"kind": "ftp", "url": "ftp://x"},
            }
        )


@pytest.mark.parametrize("source", [S3, URL])
def test_a_platform_signed_source_is_valid(source: UrlSource | S3Source) -> None:
    assert source_signature_valid(key=KEY, workspace_id=WS, ref=_signed(source))


@pytest.mark.parametrize(
    "forged",
    [
        S3.model_copy(update={"bucket": "someone-elses"}),
        S3.model_copy(update={"key": "jobs/2/out.mp4"}),
        S3.model_copy(update={"region": "us-east-1"}),
        S3.model_copy(update={"credential_id": "cred-2"}),
        S3.model_copy(update={"credential_type": "aws_s3"}),
        S3.model_copy(update={"version_id": "v9"}),
    ],
)
def test_changing_any_field_of_a_signed_source_breaks_the_signature(forged: S3Source) -> None:
    ref = _signed(S3).model_copy(update={"source": forged})
    assert not source_signature_valid(key=KEY, workspace_id=WS, ref=ref)


def test_a_signature_is_bound_to_its_workspace_ref_and_key() -> None:
    ref = _signed(S3)
    assert not source_signature_valid(key=KEY, workspace_id="ws-2", ref=ref)
    assert not source_signature_valid(key=b"x" * 32, workspace_id=WS, ref=ref)
    moved = ref.model_copy(update={"id": "b2"})
    assert not source_signature_valid(key=KEY, workspace_id=WS, ref=moved)


@pytest.mark.parametrize("sig", [None, "", "0" * 64])
def test_an_unsigned_or_made_up_signature_is_invalid(sig: str | None) -> None:
    assert not source_signature_valid(key=KEY, workspace_id=WS, ref=_ref(S3, sig=sig))


def test_a_ref_with_no_source_has_nothing_to_verify() -> None:
    assert not source_signature_valid(key=KEY, workspace_id=WS, ref=_ref(None, sig="abc"))


def test_the_canonical_form_ignores_construction_order() -> None:
    reordered = S3Source.model_validate(
        {
            "credential_type": "aws_role",
            "credential_id": "cred-1",
            "region": "ap-southeast-2",
            "key": "jobs/1/out.mp4",
            "bucket": "renders",
            "kind": "s3",
        }
    )
    assert canonical_source(reordered) == canonical_source(S3)


def test_an_envelope_binary_may_name_its_s3_location() -> None:
    binary = EnvelopeBinary.model_validate(
        {
            "url": "https://renders.s3.amazonaws.com/out.mp4?sig",
            "s3": {"bucket": "renders", "key": "jobs/1/out.mp4"},
        }
    )
    assert binary.s3 is not None and binary.s3.region is None
    assert EnvelopeBinary.model_validate({"url": "https://x/y"}).s3 is None
    with pytest.raises(ValidationError):
        EnvelopeBinary.model_validate({"url": "https://x/y", "s3": {"bucket": "b"}})
