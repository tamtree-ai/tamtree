# @tamtree/client

Typed definitions for the Tamtree `/v1` API, generated from the OpenAPI schema by
[openapi-typescript](https://github.com/openapi-ts/openapi-typescript) (MIT).

`index.d.ts` is **generated** — do not edit it by hand; run `make clients` from the
repo root to regenerate.

## Usage

Pair the `paths` type with a fetch client such as
[`openapi-fetch`](https://openapi-ts.dev/openapi-fetch/) for a fully typed client:

```ts
import createClient from "openapi-fetch";
import type { paths } from "@tamtree/client";

const client = createClient<paths>({
  baseUrl: "https://tamtree.example",
  headers: { Authorization: `Bearer ${process.env.TAMTREE_API_KEY}` },
});

const { data } = await client.POST("/v1/flows/{flow_id}/run", {
  params: { path: { flow_id: flowId } },
});
```
