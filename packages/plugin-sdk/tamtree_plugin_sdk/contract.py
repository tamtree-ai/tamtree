"""§17.2 companion — the output-schema *dialect* a manifest may declare.

`PortSpec.output_schema` is checked against this at parse time, so it is plugin
contract: a node author has to know what a manifest may say. Everything that
*uses* a contract — inference from observed data, merging, the editor's field
rows, drift detection — is engine behaviour and stays in the kernel's
`tamtree_kernel.contract` (D17, C5).

The dialect is JSON Schema's object vocabulary — `type`, `properties`,
`items`, `required` — and deliberately nothing more: no `$ref`, no
`oneOf`/`allOf`, no remote resolution. Everything here has to survive a round
trip through a typed-row editor that a non-developer uses, and a construct the
editor cannot render is a construct that would be silently dropped on save.
"""

from typing import Any, Final

#: The JSON Schema `type` values this dialect admits.
SCHEMA_TYPES: Final = frozenset(
    {"string", "number", "integer", "boolean", "object", "array", "null"}
)

#: How deep inference and validation walk. Deeper than this and the editor is
#: rendering a tree nobody maps by hand; the walk stops rather than refusing,
#: so a deep payload yields a usable shallow contract instead of an error.
MAX_DEPTH: Final = 6


# -- validation -----------------------------------------------------------------


def validate_schema(schema: Any, *, where: str) -> dict[str, Any]:
    """Refuse anything outside the dialect above, at parse time.

    Returns the schema unchanged when it is admissible. `where` names the field
    being validated so a manifest author reads "outputs[0].output_schema", not
    "value is not a valid dict".
    """
    _validate(schema, where=where, depth=0)
    return dict(schema)


def _validate(schema: Any, *, where: str, depth: int) -> None:
    if not isinstance(schema, dict):
        raise ValueError(f"{where}: a schema has to be a JSON object, got {type(schema).__name__}")
    if depth >= MAX_DEPTH:
        return
    for unsupported in ("$ref", "oneOf", "anyOf", "allOf", "not"):
        if unsupported in schema:
            raise ValueError(
                f"{where}: {unsupported!r} is not supported. This dialect is "
                "type/properties/items/required — enough to render as typed fields, "
                "which is the point"
            )
    kind = schema.get("type")
    if kind is not None:
        names = kind if isinstance(kind, list) else [kind]
        for name in names:
            if not isinstance(name, str) or name not in SCHEMA_TYPES:
                raise ValueError(
                    f"{where}: unknown type {name!r}, expected one of "
                    f"{', '.join(sorted(SCHEMA_TYPES))}"
                )
    properties = schema.get("properties")
    if properties is not None:
        if not isinstance(properties, dict):
            raise ValueError(f"{where}.properties: has to be an object of field → schema")
        for name, child in properties.items():
            if not isinstance(name, str):
                raise ValueError(f"{where}.properties: field names have to be strings")
            _validate(child, where=f"{where}.properties[{name!r}]", depth=depth + 1)
    items = schema.get("items")
    if items is not None:
        # A tuple-typed array (`items: [...]`) is out of dialect for the reason
        # `oneOf` is: the row editor has one type per row.
        _validate(items, where=f"{where}.items", depth=depth + 1)
    required = schema.get("required")
    if required is not None and (
        not isinstance(required, list) or not all(isinstance(name, str) for name in required)
    ):
        raise ValueError(f"{where}.required: has to be a list of field names")
