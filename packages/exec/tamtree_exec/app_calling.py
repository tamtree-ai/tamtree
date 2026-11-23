"""The App calling convention — one implementation, three callers (D-RT9).

An App is a directory of the author's code that a workflow calls one function
inside. *How* that call is made — which file, which arguments, what a return
value means — is a contract with the person who wrote the App, and it is
documented as one in
`https://docs.tamtree.io/developer-guide/add-capabilities/apps/`. This module is that contract
as code:

* the **App pod's agent** runs it in production (`tamtree_runtime_agent.app_exec`
  is a three-line adapter over what is here), and
* **`tamtree app run`** runs it on the author's laptop, which is only worth
  having if the two agree exactly.

It lives in the SDK for the reason `sandbox.py` does (T1.1): the runtime repo is
proprietary and the product repo cannot import it, so a convention implemented
there and re-implemented here would be two launchers that pass the same tests
today and diverge on the first fix applied to one of them. The whole promise of
a local runner is that its output is the hosted run's; a second copy of the shim
is that promise with a way to be false.

**The convention**, settled 2026-08-26 because nothing in the spec had:

* Entrypoints are top-level functions in **`main.py`** (`main.js`) at the root
  of the App's published tree. The manifest declares them by bare name, which is
  what makes an `app@3#price_order` pin readable, and a bare name needs a
  conventional home.
* The function is passed whichever of **`items`, `inputs`, `variables`** it
  declares, in that order. `def price_order(items)` is the common case and
  should not have to accept two arguments it ignores. Python is inspected;
  JavaScript is handed all three and ignores the rest itself, which is that
  language's own way of asking for less.
* **What it returns becomes the step's items.** Not a mutated global — a
  function that returns its result is the shape an author can unit-test without
  us.

The call itself is a few lines of generated code that `run_code` then runs under
exactly the SEC-D1 confinement a Code step gets: one execution path, two
authoring surfaces (D-RT8). An App running under weaker confinement than a
snippet would be the point of the whole tier inverted.

Everything the shim can refuse, it refuses with a sentence about the App: a
missing `main.py`, a name the module does not define, a parameter we have no
value for. The alternative is an `AttributeError` traceback from inside
generated code the author has never seen.
"""

from __future__ import annotations

from tamtree_exec.code_execution import PackagePaths

__all__ = ["ENTRY_MODULE", "app_paths", "render_call"]

#: The one file an App must have. Named here rather than in the manifest so an
#: App's layout is a convention with one spelling, not a per-App setting.
ENTRY_MODULE = "main"

#: Where an App's own tree sits under its root — `/app/src` in a built image,
#: and the same shape in the temporary tree `tamtree app run` lays out, so the
#: generated shim below is identical in both.
SOURCE_DIR = "src"


def app_paths(*, root: str, language: str, site_packages: str | None = None) -> PackagePaths:
    """Where this App's own code and its locked packages live, as the sandbox's
    filesystem grant.

    `read_roots` is the App's root and nothing else: the image has the agent's
    own site-packages elsewhere, and a grant that reached them would let a
    tenant read the code that confines them.

    `site_packages` overrides the default location for a caller that has the
    App's dependencies somewhere else — `tamtree app run --site-packages`, which
    is a laptop pointing at a virtualenv it already has. In an image it is never
    passed, because the build put them where this function says.
    """
    base = root.rstrip("/") or "/app"
    python_path = site_packages or f"{base}/packages/site-packages"
    return PackagePaths(
        python_path=python_path if language == "python" else None,
        deno_dir=f"{base}/packages/deno" if language == "javascript" else None,
        # The grant follows the paths rather than being written twice: a
        # site-packages directory outside the App's root is unreadable to the
        # sandbox unless it is named here, and finding that out is a
        # `ModuleNotFoundError` for a package that is plainly installed.
        read_roots=(base,) if site_packages is None else (base, site_packages),
    )


def render_call(*, root: str, language: str, entrypoint: str) -> str:
    """The few lines that import the App and call one of its functions."""
    source = f"{root.rstrip('/') or '/app'}/{SOURCE_DIR}"
    if language == "javascript":
        return _JS.format(source=_js(source), entrypoint=_js(entrypoint), module=ENTRY_MODULE)
    return _PY.format(source=repr(source), entrypoint=repr(entrypoint), module=ENTRY_MODULE)


def _js(value: str) -> str:
    """A JSON-ish string literal for the generated JavaScript. Both values are
    ours — a path we built and an entrypoint the manifest already validated as
    an identifier — but generated code that interpolates without escaping is a
    habit worth not having."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


# The Python launcher execs this with `items`, `inputs` and `variables` already
# bound, and reads `items` back afterwards — so assigning to it here is the same
# gesture a Code step makes, and the App's return value lands in the same place.
_PY = """
import sys as _sys

_sys.path.insert(0, {source})
try:
    import {module} as _app
except ModuleNotFoundError as _error:
    if _error.name != "{module}":
        raise
    raise RuntimeError(
        "this App has no {module}.py at the root of its tree"
    ) from None

_entry = getattr(_app, {entrypoint}, None)
if not callable(_entry):
    raise RuntimeError(
        "this App's {module}.py defines no function called " + {entrypoint}
    )

import inspect as _inspect

_available = {{"items": items, "inputs": inputs, "variables": variables}}
_wants = []
for _param in _inspect.signature(_entry).parameters.values():
    if _param.kind in (_param.VAR_POSITIONAL, _param.VAR_KEYWORD):
        continue
    if _param.name not in _available:
        if _param.default is not _param.empty:
            continue
        raise RuntimeError(
            "this App's " + {entrypoint} + " asks for '" + _param.name
            + "', and a step can only pass items, inputs or variables"
        )
    _wants.append(_param.name)

items = _entry(*[_available[_name] for _name in _wants])
if items is None:
    raise RuntimeError(
        "this App's " + {entrypoint} + " returned nothing — return the items the step should output"
    )
"""

# The JavaScript launcher evaluates the code as an async function body with the
# same three bindings, so `await import` works and `items` is reassignable.
# Every argument is passed: a JS function that declares fewer simply ignores the
# rest, which is this language's own version of taking what it asks for.
_JS = """
const _module = await import("file://" + {source} + "/{module}.js");
const _entry = _module[{entrypoint}];
if (typeof _entry !== "function") {{
  throw new Error(
    "this App's {module}.js exports no function called " + {entrypoint}
  );
}}
items = await _entry(items, inputs, variables);
if (items === undefined || items === null) {{
  throw new Error(
    "this App's " + {entrypoint} +
      " returned nothing — return the items the step should output"
  );
}}
"""
