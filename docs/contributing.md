# Contributing

Tamtree is developed from source with a fast local product loop.

```sh
make bootstrap   # uv sync + pnpm install + infra up + db upgrade + seed --dev
make dev         # API (hot reload) on :8000 + Vite dev server on :5173
```

`make bootstrap` prints the seeded dev credentials and populates the
example-flow gallery; it is idempotent and refuses to run under
`TAMTREE_ENV=prod`.

Run the gates before every commit:

```sh
make gates          # ruff + ruff format + mypy + pytest + lint-imports (+ pnpm when JS is touched)
make kernel-smoke   # §20.1 zero-plugin boot (release-blocking)
```

The full contributor guide — the product loop in detail, authoring a plugin,
and the mechanically-enforced rules (coverage gates, import boundaries, license
policy) — is in
**[CONTRIBUTING.md](https://github.com/tamtree/tamtree/blob/main/CONTRIBUTING.md)**
at the repo root. See also [Authoring nodes & tools](authoring-nodes.md) and
[Plugins](plugins.md).
