"""The `minio` credential type — data, not code (D-G6).

**Why a new type rather than reusing `aws_s3`.** The connector guidance is to
prefer an existing credential shape over contributing one, and `aws_s3` is the
obvious candidate: it already carries an access key, a secret and a region, and
the built-in S3 nodes even read an `endpoint_url` off the decrypted payload. But
`aws_s3` does not *declare* that field, and the credential form renders from the
declaration — so there is no way for a user to enter the endpoint of a MinIO
instance. Reuse here would not read oddly, it would not work.

The type name must equal the entry-point name or the registry refuses the boot;
a clash with an existing type is likewise a refusal rather than a precedence,
because a shadowed credential type would store a user's secret in a
differently-shaped record than the form they filled in.
"""

from typing import Final

from tamtree_plugin_sdk import CredentialFieldSpec, CredentialTypeSpec

__all__ = ["MINIO_CREDENTIAL_TYPE"]


MINIO_CREDENTIAL_TYPE: Final = CredentialTypeSpec(
    type="minio",
    display_name="MinIO / S3-compatible",
    description=(
        "Access key pair plus the endpoint of an S3-compatible object store "
        "(MinIO, Cloudflare R2, Ceph, SeaweedFS, or AWS S3 itself)."
    ),
    auth_kind="api_key",
    fields=[
        # Required, and the whole reason this type exists. Leave it blank only
        # when talking to AWS S3 proper, where the region picks the endpoint.
        CredentialFieldSpec(
            name="endpoint_url",
            label="Endpoint URL",
            secret=False,
            required=True,
            placeholder="http://minio:9000",
        ),
        CredentialFieldSpec(name="access_key_id", label="Access key", secret=False),
        CredentialFieldSpec(name="secret_access_key", label="Secret key", secret=True),
        CredentialFieldSpec(
            name="region",
            label="Region",
            secret=False,
            required=False,
            placeholder="us-east-1",
        ),
    ],
)
