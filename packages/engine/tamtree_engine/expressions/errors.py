"""§6.7 expression errors: every violation or evaluation failure raises
`ExpressionError`, which the node executor surfaces as the node error
`{code: "EXPR_ERROR", expression, field, message}`.

The person reading the error is the flow's *author*, not a Python
programmer, so the words are their problem: which parameter, which part of
their expression, and what to do next. Nothing here ever repeats an
interpreter message like "'NoneType' object is not subscriptable" — the
evaluator translates those before they get this far, and this class is what
assembles the pieces into one sentence for the surfaces that can only show
one (Temporal's failure payload, the worker log, `runs.error`).
"""

from typing import Any

__all__ = ["ExpressionError"]


class ExpressionError(Exception):
    """Any §6.7 violation (forbidden syntax, unknown name, unsafe access)
    or runtime evaluation failure.

    Carries the author's coordinates so the node error envelope can echo
    them back: `expression` is the source text between the `{{ }}`, and
    `field` the parameter that held it. Both are filled in by whoever knows
    them — the evaluator has the expression, only `ctx.param` knows the
    parameter name — so either may be absent, and the rendering degrades to
    whatever is known.
    """

    code = "EXPR_ERROR"

    def __init__(
        self,
        message: str,
        expression: str | None = None,
        *,
        field: str | None = None,
        hint: str | None = None,
    ) -> None:
        super().__init__(message)
        #: What went wrong, in the author's terms and naming their own
        #: sub-expression — e.g. "$json['data'] is empty (null), so
        #: ['items'] cannot be read from it".
        self.message = message
        self.expression = expression
        self.field = field
        #: The next move, when there is an obvious one. Kept apart from
        #: `message` so a surface with room can show it and a surface with
        #: one line can drop it.
        self.hint = hint

    def __str__(self) -> str:
        """The whole story on one line — for logs, Temporal payloads and any
        reader that has no structure to lay out."""
        headline = self.headline()
        if not self.hint:
            return headline
        # The two are separate sentences everywhere else; running them together
        # unpunctuated is how "…read from it Check that…" happens.
        stop = "" if headline.endswith((".", "!", "?")) else "."
        return f"{headline}{stop} {self.hint}"

    def headline(self) -> str:
        """`message`, prefixed with wherever it happened."""
        where = self.where()
        return f"{where}: {self.message}" if where else self.message

    def where(self) -> str | None:
        """Where this went wrong, in words: the parameter, the expression, or
        both when both are known — `None` when neither is.

        A surface with layout (the run page) has the same facts as separate
        fields and renders them its own way; this is for the ones that get a
        single line and must still say enough to act on.
        """
        braced = None if self.expression is None else f"{{{{ {self.expression.strip()} }}}}"
        if self.field is None:
            return None if braced is None else f"The expression {braced}"
        if braced is None:
            return f"The {self.field!r} parameter"
        return f"The {self.field!r} parameter ({braced})"

    def as_node_error(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "expression": self.expression,
            "field": self.field,
            "message": self.message,
            "hint": self.hint,
        }
