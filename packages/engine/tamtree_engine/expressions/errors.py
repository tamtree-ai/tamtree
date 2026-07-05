"""§6.7 expression errors: every violation or evaluation failure raises
`ExpressionError`, which the node executor surfaces as the node error
`{code: "EXPR_ERROR", expression, message}`."""

from typing import Any

__all__ = ["ExpressionError"]


class ExpressionError(Exception):
    """Any §6.7 violation (forbidden syntax, unknown name, unsafe access)
    or runtime evaluation failure. Carries the source expression so the
    node error envelope can echo it back to the author."""

    code = "EXPR_ERROR"

    def __init__(self, message: str, expression: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.expression = expression

    def as_node_error(self) -> dict[str, Any]:
        return {"code": self.code, "expression": self.expression, "message": self.message}
