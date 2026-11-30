# Knowledge HTTP mock

A knowledge service over a JSON file that speaks Tamtree's
[knowledge HTTP contract](../../docs/contracts/knowledge-http.yaml). Use it to:

- try a knowledge base on the core `http` provider with nothing else installed;
- develop against a cloud-only knowledge provider (Bedrock, Vertex, Vectara) locally;
- start your own service in front of your own store: `app.py` imports nothing from Tamtree.

## Run it

```sh
docker build -t tamtree-kb-mock .
docker run --rm -p 8088:8088 -v kb-mock:/data tamtree-kb-mock
```

or, without Docker:

```sh
pip install fastapi uvicorn
uvicorn app:app --port 8088
```

Optional environment:

| Variable | Effect |
|---|---|
| `KNOWLEDGE_MOCK_FILE` | Where documents are kept (default `./data.json`, `/data/data.json` in the image). |
| `KNOWLEDGE_MOCK_TOKEN` | Require `Authorization: Bearer <token>`. |
| `KNOWLEDGE_MOCK_SIGNING_SECRET` | Require a valid Standard Webhooks signature (`whsec_…`). |

## Connect a knowledge base

1. In Studio, add a **Knowledge service (HTTP)** credential with the URL
   `http://host.docker.internal:8088` (or wherever it runs), plus the token or
   signing secret if you set one.
2. Create a knowledge base. At **Where should it live?**, choose **A knowledge
   provider**, then **Your own service (HTTP)**, pick that credential, and turn on
   **Accepts uploads** (filters are on by default).
3. Upload a document; it is indexed here, and Tamtree keeps no copy.

Search is term overlap, one chunk per paragraph. It exercises the contract; it is
not a ranker.
