# Security policy

## Reporting a vulnerability

**Please do not report security problems in public issues, pull requests or
discussions.**

Report them privately, in either of two ways:

1. **GitHub (preferred):** open the repository's **Security** tab and choose
   **Report a vulnerability**. The report stays private between you and the
   maintainers, and we can work on a fix with you there.
2. **Email:** [tamtreeio@gmail.com](mailto:tamtreeio@gmail.com), with
   "Security" in the subject line.

A useful report includes:

- the version or commit you tested, and how Tamtree was deployed (Docker
  Compose, Helm or from source);
- what an attacker can do, and what they need first (an account, a role, a
  network position);
- steps or a proof of concept that reproduce it;
- any logs, requests or screenshots that show it.

## What happens next

- We aim to acknowledge your report within **5 working days**, and to give
  you a first assessment within **10 working days**.
- We keep you informed while we work on a fix, and agree a disclosure date
  with you. Our default is to publish an advisory when the fix is released,
  and no later than **90 days** after your report.
- If you would like credit, we name you in the advisory. Tell us if you would
  rather stay anonymous.

We do not currently run a paid bug bounty.

## Supported versions

Tamtree is before its 1.0 release. Security fixes go into the latest release
only; please upgrade to it before reporting, if you can.

| Version | Security fixes |
|---|---|
| Latest release | Yes |
| Older releases | No |

## Scope

In scope: the code in this repository, including the server, workers, editor,
the plugin SDK, the clients, the widget, the bundled plugins and the Docker
Compose and Helm deployment files.

Out of scope:

- third-party plugins and the services Tamtree connects to (report those to
  their authors);
- problems that need an already-compromised host, a malicious instance
  operator, or a deployment that ignores the documented security settings;
- findings from automated scanners with no demonstrated impact;
- denial of service through traffic volume alone.

## Testing in good faith

Test only against your own installation. Do not access, change or delete
other people's data, and do not degrade a service other people rely on. If
you follow this policy, we will not pursue or support legal action against
you for your research.
