"""Tamtree AI layer: LiteLLM adapter, agent harness, skills, personas, memory, RAG, MCP."""

from tamtree_kernel.pricing import pin_catalog

# T16: before any submodule reaches `from litellm.router import Router`.
# litellm decides whether to fetch its cost map from the network at *import*
# time, so a pin applied afterwards is applied too late to have any effect.
pin_catalog()

__version__ = "0.1.0.dev0"
