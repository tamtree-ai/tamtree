# Tamtree client SDKs

Typed clients for the public `/v1` API (kickoff / status / stream / HiL-resume),
**generated** from the committed OpenAPI schema
(`packages/server/tests/data/openapi_v1.json`) — do not hand-edit generated code.

| Client | Path | Generator (license) |
|---|---|---|
| Python — `tamtree-client` | [`python/`](python/) | [openapi-python-client](https://github.com/openapi-generators/openapi-python-client) (MIT) |
| TypeScript — `@tamtree/client` | [`typescript/`](typescript/) | [openapi-typescript](https://github.com/openapi-ts/openapi-typescript) (MIT) |

Both generators and their emitted code are MIT-compatible (§18.3). The generated
packages are **standalone** — not Tamtree workspace members — so they carry their
own `pyproject.toml` / `package.json` and are published independently.

## Regenerate

```sh
make clients          # regenerate both from the OpenAPI schema
make clients-check    # CI gate: fail if the committed output is stale
```

Generation is deterministic (pinned tool versions in `scripts/gen_clients.sh`), so
`make clients` produces byte-identical output and the committed `clients/` is the
source of truth. When the `/v1` schema changes, regenerate the OpenAPI snapshot
(`UPDATE_SNAPSHOTS=1 pytest .../test_openapi_v1_snapshot_is_committed`) and rerun
`make clients` in the same change.
