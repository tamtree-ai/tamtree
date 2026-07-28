"""OB2-T11: the observability vendor catalog — **data, not integrations**.

OB-D3 said Tamtree ships no per-vendor telemetry *code*, and that still holds:
every connector in this file is delivered by the one OTLP/HTTP exporter the SDK
already provides. What differs between vendors is three strings — where to POST,
what the auth header is called, and how the credential is folded into it — so
that is all a preset carries. Adding Vendor X is a `PresetSpec` literal and a
docs line, not an integration.

Four things a preset declares:

* **the endpoint** — a default (or empty, when only the customer knows their
  region/host) and whether it is a *base* that needs `/v1/traces` appended.
  Resolution goes through `telemetry.otlp_traces_url`, the same rule the
  operator's own exporter follows.
* **the credential type** — an existing `/api/credentials` type, never a new
  store. `basic_auth` covers every key-pair vendor and `api_key` every
  single-token one, so OB2-T11 introduced **no** new credential type.
* **the header recipe** — how a decrypted payload becomes request headers. The
  recipe is declarative on purpose: a recipe that could run code would be a
  vendor integration wearing a data costume.
* **options** — the non-secret per-connector parameters that are neither
  endpoint nor credential (LangSmith's project, Honeycomb's dataset). Their
  values are safe to show in the UI and to log; credential material never
  appears here.

**Trace URLs (OB2-T14) are opt-in per connector, by design.** A vendor's trace
page is keyed by *their* project identifier, which is not derivable from an API
key — so a template names an option, and the deep link renders only once the
admin has supplied it. That is why `trace_url_template` is empty for vendors
whose URL needs an id we cannot know, rather than guessed at.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from urllib.parse import urlparse

__all__ = [
    "PRESETS",
    "ConnectorOptionSpec",
    "HeaderRecipe",
    "PresetSpec",
    "build_headers",
    "resolve_endpoint",
    "trace_url",
]


@dataclass(frozen=True)
class ConnectorOptionSpec:
    """A non-secret per-connector parameter. Shown in the add-connector form,
    stored in `observability_connectors.options`, safe to display."""

    name: str
    label: str
    required: bool = False
    placeholder: str = ""
    help: str = ""


@dataclass(frozen=True)
class HeaderRecipe:
    """How a decrypted credential becomes OTLP request headers.

    Two kinds, which between them cover every vendor in the catalog:

    * ``basic`` — `Authorization: Basic b64(user:pass)`, from a `basic_auth`
      credential. Langfuse (public/secret key) and Grafana Cloud (instance
      id/token) are both this shape.
    * ``header`` — a single named header carrying the token, optionally
      prefixed (`Bearer `). Datadog, Honeycomb and LangSmith are this shape.

    `option_headers` adds non-secret headers from connector options (LangSmith's
    project, Honeycomb's dataset). `header_name_field` lets a credential carry
    the header *name* too — the `api_key` type already offers that field, which
    is what makes `generic-otlp` work against a collector nobody has met.
    """

    kind: str  # "basic" | "header" | "none"
    username_field: str = "username"
    password_field: str = "password"
    header_name: str = ""
    header_name_field: str = ""
    value_field: str = "api_key"
    value_prefix: str = ""
    option_headers: tuple[tuple[str, str], ...] = ()  # (header name, option name)


@dataclass(frozen=True)
class PresetSpec:
    preset: str
    display_name: str
    description: str
    #: "" when the customer must supply it (region- or tenant-specific hosts).
    endpoint_default: str
    #: True ⇒ `endpoint_default`/the admin's value is a base and gains
    #: `/v1/traces`; False ⇒ it is the full traces URL already.
    endpoint_is_base: bool
    #: The `/api/credentials` type this preset expects. "" ⇒ auth optional.
    credential_type: str
    recipe: HeaderRecipe
    docs_url: str
    options: tuple[ConnectorOptionSpec, ...] = ()
    #: `{trace_id}` plus any option name, e.g. `{project_id}`. Empty ⇒ this
    #: vendor gets no "Open in …" link (OB2-T14).
    trace_url_template: str = ""
    endpoint_editable: bool = True
    extra_headers: dict[str, str] = field(default_factory=dict)


# Endpoint and header shapes below are each recorded with the vendor doc they
# came from. Where a vendor's own docs offer several hosts (region/tenant), the
# default is left empty rather than guessing a customer's region wrong.
PRESETS: dict[str, PresetSpec] = {
    "generic-otlp": PresetSpec(
        preset="generic-otlp",
        display_name="OTLP endpoint",
        description=(
            "Any OpenTelemetry collector or backend that accepts OTLP over HTTP. "
            "Supply the endpoint; add a credential if it needs one."
        ),
        endpoint_default="",
        endpoint_is_base=True,
        # Optional: a collector inside your own network often needs no auth.
        credential_type="api_key",
        recipe=HeaderRecipe(
            kind="header",
            header_name="Authorization",
            # The `api_key` credential type carries an optional `header_name`
            # field — so a collector wanting `X-Api-Key` needs no new preset.
            header_name_field="header_name",
            value_field="api_key",
        ),
        docs_url="https://opentelemetry.io/docs/specs/otlp/#otlphttp",
    ),
    "langfuse": PresetSpec(
        preset="langfuse",
        display_name="Langfuse",
        description="LLM observability. Traces appear under the project the keys belong to.",
        # Langfuse's OTLP endpoint is `<host>/api/public/otel`, and the SDK
        # appends `/v1/traces`. Host differs per region (cloud EU/US or
        # self-hosted), so the admin supplies it.
        endpoint_default="https://cloud.langfuse.com/api/public/otel",
        endpoint_is_base=True,
        credential_type="basic_auth",
        # Langfuse authenticates OTLP with Basic auth over the key pair:
        # username = public key (pk-lf-…), password = secret key (sk-lf-…).
        recipe=HeaderRecipe(kind="basic"),
        docs_url="https://langfuse.com/docs/opentelemetry/get-started",
        options=(
            ConnectorOptionSpec(
                name="project_id",
                label="Project ID",
                placeholder="cm0abc123…",
                help=(
                    "Optional. From your Langfuse project URL — enables the "
                    "“Open in Langfuse” link on run detail."
                ),
            ),
        ),
        # Langfuse trace pages are project-scoped, and the project id is not
        # derivable from the keys — hence the option above, and no link without
        # it. `{host}` is filled from the connector's own endpoint.
        trace_url_template="{host}/project/{project_id}/traces/{trace_id}",
    ),
    "langsmith": PresetSpec(
        preset="langsmith",
        display_name="LangSmith",
        description="LangChain's tracing platform. Traces land in the named project.",
        endpoint_default="https://api.smith.langchain.com/otel",
        endpoint_is_base=True,
        credential_type="api_key",
        # LangSmith's OTLP ingest takes the API key in `x-api-key` and routes
        # to a project via the `Langsmith-Project` header.
        recipe=HeaderRecipe(
            kind="header",
            header_name="x-api-key",
            value_field="api_key",
            option_headers=(("Langsmith-Project", "project"),),
        ),
        docs_url="https://docs.smith.langchain.com/observability/how_to_guides/trace_with_opentelemetry",
        options=(
            ConnectorOptionSpec(
                name="project",
                label="Project",
                required=True,
                placeholder="default",
                help="The LangSmith project traces are filed under.",
            ),
        ),
    ),
    "datadog": PresetSpec(
        preset="datadog",
        display_name="Datadog",
        description=(
            "Datadog APM. Point this at a Datadog Agent's OTLP receiver "
            "(the Agent forwards to your site)."
        ),
        # Datadog ingests OTLP through the Agent's own receiver rather than a
        # public per-site OTLP URL, so the default is the Agent's documented
        # HTTP receiver port; an admin running the Agent elsewhere edits it.
        endpoint_default="http://localhost:4318",
        endpoint_is_base=True,
        credential_type="api_key",
        recipe=HeaderRecipe(kind="header", header_name="DD-API-KEY", value_field="api_key"),
        docs_url="https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest_in_the_agent/",
    ),
    "honeycomb": PresetSpec(
        preset="honeycomb",
        display_name="Honeycomb",
        description="Honeycomb tracing. The dataset groups these traces in the UI.",
        endpoint_default="https://api.honeycomb.io",
        endpoint_is_base=True,
        credential_type="api_key",
        # Honeycomb takes the ingest key in `x-honeycomb-team`; the dataset
        # header is optional for an environment-scoped key.
        recipe=HeaderRecipe(
            kind="header",
            header_name="x-honeycomb-team",
            value_field="api_key",
            option_headers=(("x-honeycomb-dataset", "dataset"),),
        ),
        docs_url="https://docs.honeycomb.io/send-data/opentelemetry/",
        options=(
            ConnectorOptionSpec(
                name="dataset",
                label="Dataset",
                placeholder="tamtree",
                help="Optional for environment-scoped ingest keys.",
            ),
        ),
    ),
    "grafana-tempo": PresetSpec(
        preset="grafana-tempo",
        display_name="Grafana Tempo",
        description=(
            "Grafana Cloud Traces or self-hosted Tempo. Grafana Cloud "
            "authenticates with your instance ID and an access token."
        ),
        # Grafana Cloud's OTLP gateway is per-zone and self-hosted Tempo is
        # per-install; neither has a default we could pick correctly.
        endpoint_default="",
        endpoint_is_base=True,
        credential_type="basic_auth",
        # Grafana Cloud: username = numeric instance ID, password = token.
        # Self-hosted Tempo without auth: leave the credential unset.
        recipe=HeaderRecipe(kind="basic"),
        docs_url="https://grafana.com/docs/grafana-cloud/send-data/otlp/",
    ),
}


#: The OTLP/HTTP signal path for traces, appended to a base endpoint.
_TRACES_PATH = "/v1/traces"


def resolve_endpoint(preset: PresetSpec, endpoint: str) -> str:
    """The full URL spans are POSTed to, from the admin's (or preset's) value.

    Resolved once at write time and stored, so the exporter never re-derives it
    — but the *egress* check is re-run when the exporter is built, because a
    hostname's answer can change between config time and connect time.

    **Deviation from `telemetry._otlp_traces_endpoint` (deliberate).** That
    helper leaves a base endpoint verbatim when it already names a path, which
    is the right guess for an operator's `OTEL_EXPORTER_OTLP_ENDPOINT` — it may
    be either form and nothing else knows which. Here the preset *declares*
    which form it is, and the three vendors whose documented base carries a path
    (Langfuse `/api/public/otel`, LangSmith `/otel`, Grafana `/otlp`) all still
    need `/v1/traces` appended. Applying the operator heuristic would have
    silently POSTed every batch to the vendor's base URL, so `endpoint_is_base`
    means *always append* — except when the admin has already typed the signal
    path, which is the one case both readings agree on.
    """
    raw = (endpoint or preset.endpoint_default).strip()
    if not raw:
        return ""
    if not preset.endpoint_is_base:
        return raw
    trimmed = raw.rstrip("/")
    return trimmed if trimmed.endswith(_TRACES_PATH) else f"{trimmed}{_TRACES_PATH}"


def build_headers(
    preset: PresetSpec, payload: dict[str, str], options: dict[str, str]
) -> dict[str, str]:
    """Assemble the OTLP request headers for one connector.

    `payload` is the decrypted credential (empty when the connector has none —
    a collector on a trusted network is a real case). Never logged, never
    returned to an API caller: the only consumer is the exporter that is about
    to make the request.
    """
    headers = dict(preset.extra_headers)
    recipe = preset.recipe
    if recipe.kind == "basic":
        user = payload.get(recipe.username_field, "")
        secret = payload.get(recipe.password_field, "")
        if user or secret:
            token = base64.b64encode(f"{user}:{secret}".encode()).decode()
            headers["Authorization"] = f"Basic {token}"
    elif recipe.kind == "header":
        value = payload.get(recipe.value_field, "")
        if value:
            name = (
                payload.get(recipe.header_name_field, "").strip()
                if recipe.header_name_field
                else ""
            ) or recipe.header_name
            if name:
                headers[name] = f"{recipe.value_prefix}{value}"
    for header_name, option_name in recipe.option_headers:
        option_value = (options.get(option_name) or "").strip()
        if option_value:
            headers[header_name] = option_value
    return headers


def trace_url(preset: PresetSpec, *, endpoint: str, options: dict[str, str], trace_id: str) -> str:
    """The vendor's page for one trace, or "" when this connector cannot make
    one (no template, or a required option the admin has not supplied).

    `{host}` is the connector's own scheme+host — a self-hosted Langfuse links
    to itself, not to the vendor's cloud.
    """
    template = preset.trace_url_template
    if not template or not trace_id:
        return ""
    values: dict[str, str] = {"trace_id": trace_id, "host": _origin(endpoint)}
    for option in preset.options:
        values[option.name] = (options.get(option.name) or "").strip()
    # A template field with no value would render a URL like `…/project//traces/x`,
    # which 404s at the vendor. No link is better than a broken one.
    if any(not value for name, value in values.items() if f"{{{name}}}" in template):
        return ""
    try:
        return template.format(**values)
    except KeyError:  # pragma: no cover - a template naming a field no option supplies
        return ""


def _origin(endpoint: str) -> str:
    """scheme://host[:port] of a resolved endpoint, with the OTLP path dropped."""
    parsed = urlparse(endpoint)
    if not parsed.scheme or not parsed.netloc:
        return ""
    return f"{parsed.scheme}://{parsed.netloc}"
