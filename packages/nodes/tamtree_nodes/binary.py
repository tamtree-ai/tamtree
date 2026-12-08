"""Reading an input item's binary attachment, for every node that sends one.

A node that uploads or sends a file names the attachment in a parameter
(`binary_property`) and expects the step before it to have produced it. When
the attachment is not there, the cause is in the flow — a misspelled name, an
upstream step that emitted no file, or an upstream step that ran as a dry run
and fetched nothing — so the failure is a `StepExecutionError` the run banner
carries verbatim. A bare `ValueError` here read as `platform.unexpected`, whose
sentence tells the author the failure "is not caused by your workflow
configuration".
"""

from tamtree_plugin_sdk import BinaryRef, Item, StepExecutionError

__all__ = ["require_binary"]


def require_binary(item: Item, prop: str) -> BinaryRef:
    """The `prop` attachment on `item`, or a `StepExecutionError` that says why
    it is missing. Not retryable: the same input has the same attachments on
    attempt two."""
    binaries = item.binary or {}
    ref = binaries.get(prop)
    if ref is not None:
        return ref
    if item.json_.get("status") == "dry_run":
        # `dry_run_json`'s marker: the upstream step built its request and
        # skipped the call, so it has no response bytes to hand on.
        raise StepExecutionError(
            f"No {prop!r} file on the input item: the step before this one ran as a"
            " dry run, so it fetched nothing. Allow that step to run live in the run"
            " plan to test this one.",
            retryable=False,
        )
    others = ", ".join(repr(name) for name in sorted(binaries))
    hint = f" It has {others}." if others else " It has no files."
    raise StepExecutionError(
        f"No {prop!r} file on the input item.{hint} Check that the step before this"
        " one outputs a file under that name.",
        retryable=False,
    )
