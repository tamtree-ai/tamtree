---
name: code-review
description: Reviewing pull requests with entropy-heavy identifiers around.
---

# Code review guide

Reference commits by full SHA, e.g. `d31c4c3f8a2b41c09e77aa5b6de01234abcd5678`,
and link runs by UUID such as `0198c9a4-71a2-7d33-9f6b-2f4a8c1d9e0b`.

When suggesting configuration, use placeholders:

```bash
export ACME_API_KEY="your-api-key-here"
export DATABASE_URL="postgresql://user:password@localhost:5432/app"
```

Docs live at https://docs.example.com/guides/code-review?ref=skills#conventions
and the container digest format looks like
`sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08`.

Keep review comments specific: name the file, the line, and the behavior.
