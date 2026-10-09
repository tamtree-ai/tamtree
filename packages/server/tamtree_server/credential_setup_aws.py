"""§17.13 / §7 credential setup — the `aws_role` setup provider.

An AWS role connection is made in two places. Tamtree generates the External ID
when the connection is saved; the customer then creates a role in their own
account that trusts Tamtree's principal *together with* that id, and pastes the
role's ARN back. This module computes what the customer needs for the AWS half:
the External ID and principal to trust, a one-click CloudFormation link when a
template is published, otherwise the template and a CLI command — and, for the
step that asks for the ARN, the ways to find it.

One template serves Lambda functions, Bedrock models or both; the step's
`choice` (the role's purpose) picks which permissions the stack switches on and
what the role is called. A connection holds one role ARN, so a connection used
for both needs "Both" — not the two single-purpose stacks, whose second role
could never be pasted in.

`/api/credentials/{id}/aws-setup` and `/api/functions/aws/setup` predate setup
steps and stay, answering from the same `aws_role_setup` facts.
"""

from dataclasses import dataclass
from importlib.resources import files
from typing import ClassVar, Literal, get_args
from urllib.parse import quote

from tamtree_plugin_sdk.credential_setup import (
    CommandBlock,
    DownloadBlock,
    HowtoBlock,
    HowtoItem,
    LinkBlock,
    NoticeBlock,
    SetupBlock,
    SetupChoice,
    SetupChoiceOption,
    SetupContext,
    TextBlock,
    ValueBlock,
)

from tamtree_server.settings import Settings

__all__ = [
    "AWS_PURPOSE_CHOICE",
    "AwsPurpose",
    "AwsRoleSetup",
    "AwsRoleSetupProvider",
    "aws_role_setup",
    "role_template",
]

AwsPurpose = Literal["functions", "bedrock", "both"]

# The template parameters each purpose switches away from their defaults. The
# defaults are the Cloud Functions role, so `functions` needs none.
_PURPOSE_PARAMS: dict[str, dict[str, str]] = {
    "functions": {},
    "bedrock": {"BedrockModels": "*", "LambdaFunctions": "false"},
    "both": {"BedrockModels": "*"},
}
# A connection holds one role ARN, so `both` is one role. It keeps the Cloud
# Functions name: a connection that already has that stack updates it in place
# (`aws cloudformation deploy` on the same stack name) instead of gaining a
# second role it cannot use.
_PURPOSE_ROLE_NAME = {"functions": "functions", "bedrock": "bedrock", "both": "functions"}

AWS_PURPOSE_CHOICE = SetupChoice(
    legend="What the role is for",
    default="functions",
    options=[
        SetupChoiceOption(
            value="functions",
            label="Lambda functions",
            description="Cloud Function steps call your functions whose names start with tamtree-.",
        ),
        SetupChoiceOption(
            value="bedrock",
            label="Bedrock models",
            description=(
                "Models sign in with this role. Enable each model once in your Bedrock "
                "console first."
            ),
        ),
        SetupChoiceOption(
            value="both",
            label="Both",
            description=(
                "One role for both. If this connection already has its Lambda stack, "
                "deploying this updates it."
            ),
        ),
    ],
)

# Shown in a command wherever the user must put their own value. The stored
# default region replaces `<region>` when the connection has one; a profile is
# the user's machine's business, so it is always a placeholder.
_REGION = "<region>"
_PROFILE = "<profile>"
_TEMPLATE_FILE = "tamtree-lambda-role.yaml"


def role_template() -> str:
    """The CloudFormation template for an `aws_role` connection, as shipped."""
    return (files("tamtree_server") / "assets" / "aws" / _TEMPLATE_FILE).read_text()


@dataclass(frozen=True)
class AwsRoleSetup:
    """Everything the AWS half of a role connection needs, for one purpose."""

    external_id: str
    principal_arn: str | None
    template_url: str | None
    quick_create_url: str | None
    stack_name: str
    cli_command: str
    role_arn_command: str
    #: What the user must replace in `cli_command` — and in
    #: `role_arn_command`, which names no principal, `target_placeholders`.
    placeholders: tuple[str, ...]
    target_placeholders: tuple[str, ...]


def _cli_target(region: str) -> tuple[str, tuple[str, ...]]:
    """`--region … --profile …`, and which of the two are still placeholders."""
    region = region.strip()
    flags = f"--region {region or _REGION} --profile {_PROFILE}"
    return flags, ((_PROFILE,) if region else (_REGION, _PROFILE))


async def aws_role_setup(fields: dict[str, str], purpose: AwsPurpose) -> AwsRoleSetup:
    external_id = fields.get("external_id", "")
    settings = Settings()
    principal = settings.aws_principal_arn.strip() or None
    if principal is None:
        from tamtree_nodes.functions.aws_identity import caller_principal_arn

        principal = await caller_principal_arn()
    template_url = settings.aws_template_url.strip() or None
    # One role and one stack per connection and purpose, named rather than
    # stack-derived: an operator's AssumeRole policy is usually scoped to a
    # `tamtree-*` name prefix, and each connection's role trusts a different
    # External ID, so two connections in one account cannot share a name.
    name = f"tamtree-{_PURPOSE_ROLE_NAME[purpose]}-{external_id.removeprefix('tamtree-')[:8]}"
    extra = _PURPOSE_PARAMS[purpose]
    quick_create = None
    if template_url and principal:
        quick_create = (
            "https://console.aws.amazon.com/cloudformation/home#/stacks/quickcreate"
            f"?templateURL={quote(template_url, safe='')}"
            f"&stackName={name}"
            f"&param_TamtreePrincipalArn={quote(principal, safe='')}"
            f"&param_ExternalId={quote(external_id, safe='')}"
            f"&param_RoleName={name}"
        ) + "".join(f"&param_{key}={quote(value, safe='')}" for key, value in extra.items())
    # Quoted, so a shell does not glob `BedrockModels=*`.
    overrides = "".join(f" '{key}={value}'" for key, value in extra.items())
    target, target_placeholders = _cli_target(fields.get("region", ""))
    placeholders = target_placeholders
    if principal is None:
        placeholders = ("<Tamtree principal ARN>", *target_placeholders)
    return AwsRoleSetup(
        external_id=external_id,
        principal_arn=principal,
        template_url=template_url,
        quick_create_url=quick_create,
        stack_name=name,
        cli_command=(
            f"aws cloudformation deploy --stack-name {name} "
            f"--template-file {_TEMPLATE_FILE} --capabilities CAPABILITY_NAMED_IAM "
            f"--parameter-overrides TamtreePrincipalArn={principal or '<Tamtree principal ARN>'} "
            f"ExternalId={external_id} RoleName={name}{overrides} {target}"
        ),
        role_arn_command=(
            f"aws cloudformation describe-stacks --stack-name {name} "
            "--query \"Stacks[0].Outputs[?OutputKey=='RoleArn'].OutputValue\" "
            f"--output text {target}"
        ),
        placeholders=placeholders,
        target_placeholders=target_placeholders,
    )


def _purpose(choice: str | None) -> AwsPurpose:
    return choice if choice in get_args(AwsPurpose) else AWS_PURPOSE_CHOICE.default  # type: ignore[return-value]


class AwsRoleSetupProvider:
    """`CredentialSetupProvider` for `aws_role`: step `create-role` hands out the
    role's trust details and how to deploy it; step `connect` says where the
    resulting Role ARN is."""

    name: ClassVar[str] = "aws_role"
    credential_types: ClassVar[tuple[str, ...]] = ("aws_role",)

    async def render(self, ctx: SetupContext, step_id: str, choice: str | None) -> list[SetupBlock]:
        if step_id not in ("create-role", "connect"):
            return []
        setup = await aws_role_setup(dict(ctx.public_fields), _purpose(choice))
        if step_id == "create-role":
            return self._create_role(setup)
        return self._connect(setup)

    @staticmethod
    def _create_role(setup: AwsRoleSetup) -> list[SetupBlock]:
        blocks: list[SetupBlock] = [ValueBlock(label="External ID", value=setup.external_id)]
        if setup.principal_arn:
            blocks.append(ValueBlock(label="Tamtree's AWS principal", value=setup.principal_arn))
        else:
            blocks.append(
                NoticeBlock(
                    tone="warn",
                    title="This Tamtree has no AWS identity to share",
                    body=(
                        "Its operator must give it one before a role can trust it: an IAM "
                        "user's AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY, or an EC2, ECS "
                        "or EKS role. A Lightsail instance's own role does not count."
                    ),
                )
            )
        if setup.quick_create_url:
            blocks.append(
                LinkBlock(label="Launch in AWS", url=setup.quick_create_url, primary=True)
            )
            blocks.append(
                TextBlock(
                    body=(
                        "Review the stack in the CloudFormation console, tick the IAM "
                        "acknowledgement, and create it. Then go to step 2."
                    )
                )
            )
            return blocks
        blocks += [
            TextBlock(
                body=(
                    "Deploy the template with the AWS CLI, or upload it in the "
                    "CloudFormation console. Run the command from the folder you saved "
                    f"`{_TEMPLATE_FILE}` to."
                )
            ),
            DownloadBlock(
                label="Download template",
                filename=_TEMPLATE_FILE,
                body=role_template(),
                media_type="application/x-yaml",
            ),
            CommandBlock(
                label="CLI command",
                value=setup.cli_command,
                placeholders=list(setup.placeholders),
                note=(
                    "Use the profile of the AWS account the role belongs in, or drop "
                    "--profile to use your default credentials. IAM roles are global, "
                    "so any region works for the stack."
                ),
            ),
        ]
        return blocks

    @staticmethod
    def _connect(setup: AwsRoleSetup) -> list[SetupBlock]:
        return [
            HowtoBlock(
                title="Where to find the Role ARN",
                items=[
                    HowtoItem(
                        title="Launched with the button",
                        body=(
                            f"In the CloudFormation console, open the stack `{setup.stack_name}`, "
                            "then its Outputs tab. Copy the value of RoleArn."
                        ),
                    ),
                    HowtoItem(
                        title="Deployed with the CLI",
                        body="This prints the ARN once the stack is created:",
                        command=setup.role_arn_command,
                        placeholders=list(setup.target_placeholders),
                    ),
                    HowtoItem(
                        title="Using a role you made yourself",
                        body=(
                            "In the IAM console, open Roles and then the role. Its ARN is at "
                            "the top of the Summary. The role must trust Tamtree's principal "
                            "with this connection's External ID, from step 1."
                        ),
                    ),
                ],
            )
        ]
