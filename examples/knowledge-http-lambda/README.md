# Knowledge HTTP → Amazon Bedrock Knowledge Base

A Lambda that speaks Tamtree's [knowledge HTTP contract](../../schemas/knowledge-http.yaml)
in front of a Bedrock Knowledge Base. The knowledge stays in Bedrock: Tamtree sends
a query to the function URL and reads back chunks, with page citations where
Bedrock records them.

Use it when you already run a Bedrock Knowledge Base and want a Tamtree agent to
search it without installing the `tamtree-knowledge-bedrock` plugin.

## Deploy

```sh
sam build -t template.sam.yaml
sam deploy --guided \
  --parameter-overrides KnowledgeBaseId=ABCDEFGHIJ KnowledgeToken=$(openssl rand -hex 24)
```

The stack grants the function `bedrock:Retrieve` on that one knowledge base and
prints `ServiceUrl`.

## Connect it

1. In Studio, add a **Knowledge service (HTTP)** credential: the `ServiceUrl`, and
   the same token as `KnowledgeToken`.
2. Create a knowledge base. At **Where should it live?**, choose **A knowledge
   provider**, then **Your own service (HTTP)**, and pick that credential. Leave
   **Accepts uploads** off: Bedrock's own data sources fill the index.
3. Optionally set `AllowedKbIds` to that Tamtree knowledge base's id.

## Develop locally

Bedrock has no local emulator. Develop against
[`../knowledge-http-mock`](../knowledge-http-mock), which speaks the same contract,
and switch the credential's URL when you deploy.
