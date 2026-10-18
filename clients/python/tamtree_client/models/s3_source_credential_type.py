from enum import Enum


class S3SourceCredentialType(str, Enum):
    AWS_ROLE = "aws_role"
    AWS_S3 = "aws_s3"

    def __str__(self) -> str:
        return str(self.value)
