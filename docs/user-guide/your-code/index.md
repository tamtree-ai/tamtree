# Calling your own code

A Cloud Function step calls a function in your own AWS account and uses its reply as data. Start with the first page if you have never used AWS.

- [Your first AWS Lambda function, from zero](cloud-functions-start.md): Create an AWS account and a first function, and connect Tamtree to it.
- [Connecting with an AWS role](aws-role.md): Let Tamtree call your functions through a role in your account.
- [Connecting with AWS access keys](aws-access-keys.md): Let Tamtree call your functions with the keys of an IAM user.

## Connecting to your AWS account

A Cloud Function step signs in to AWS with one of two [credentials](../workspace/credentials/index.md). Set it up once, then pick it in any step.

<div class="grid cards" markdown>

- **AWS role** (recommended)

    No secret stored. The same connection can also serve Bedrock models.

    Set it up: [Connecting to AWS with an AWS role](../workspace/credentials/aws-role.md)

    Use it in a step: [Calling an AWS Lambda function with an AWS role](aws-role.md)

- **AWS access keys**

    An IAM user's key and secret, quick to try. Long-lived, so prefer a role for production.

    [Calling an AWS Lambda function with AWS access keys](aws-access-keys.md)

</div>
