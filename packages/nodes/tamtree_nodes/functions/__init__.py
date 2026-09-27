"""§17.13 the core `tamtree.function_providers`: `https` now, `aws_lambda` next.

Cloud Run and Azure Functions ship as first-party plugins under `plugins/`.
"""

from tamtree_nodes.functions.https import HttpsFunctionProvider

__all__ = ["FUNCTION_PROVIDERS", "HttpsFunctionProvider"]

#: The `tamtree.function_providers` entry-point target.
FUNCTION_PROVIDERS = [HttpsFunctionProvider()]
