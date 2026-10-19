# Call a URL with HTTP Request

Use the HTTP Request step to call an API or download a file. Learn how the step builds the URL and what happens when the server answers with an error.

!!! info "Before you start"
    For people who build pipelines in the app. You should know how to [use values from earlier steps](expressions.md). Takes about 5 minutes.

## What it does

The step sends one request for each item it receives and outputs one item per response. Each output item holds `status`, `headers` and, unless the step downloads a file, `body`:

- **Automatic (JSON or text)**: a JSON response becomes an object in `body`. Anything else becomes text.
- **Binary file**: the response becomes an attachment, named by *Save file as* (`data` by default). Later steps read it as a file, for example to upload it or save it as an asset.

## The URL and Query parameters

You can put a query string in the URL, fill in *Query parameters*, or do both. Tamtree merges them. If a name appears in both, the value from *Query parameters* wins.

| URL | Query parameters | Request goes to |
|---|---|---|
| `https://api.example.com/search?q=cats` | *(empty)* | `…/search?q=cats` |
| `https://api.example.com/search?q=cats` | `{"page": 2}` | `…/search?q=cats&page=2` |
| `https://api.example.com/search?q=cats` | `{"q": "dogs"}` | `…/search?q=dogs` |

A signed link, such as a presigned S3 URL from an earlier step, works as it is: map it into *URL* and leave *Query parameters* empty. Don't add parameters to a signed link, because its signature covers the query string and any change to it makes the link invalid.

## When the server answers with an error

*On error status (4xx/5xx)* decides what a status of 400 or more means.

| Setting | What happens |
|---|---|
| **Fail the step** (default) | The step fails. Its error gives the status, the first 300 characters of the response and the request ID (`x-amz-request-id` or `x-request-id`) when the server sends one. Nothing is stored, even in *Binary file* mode. |
| **Continue** | The step succeeds and outputs the error response like any other, with its `status`, `headers` and `body`. |

Pick **Continue** when an error is an answer your workflow handles. For example, a lookup that returns 404 for "not found" can feed an If step that checks `{{ $json.status }}`.

!!! note "Steps saved before October 2026"
    *Fail the step* is also the setting for HTTP Request steps that were saved before the setting existed. A step that used to succeed on an error status now fails. If a workflow relies on the old behaviour, open the step and set *On error status* to **Continue**.

## Authentication

Set *Authentication* to **Use a saved API key** to send a key from your saved credentials. The key is never stored in the workflow and never appears in run history. See [Credentials](../workspace/credentials/index.md).
