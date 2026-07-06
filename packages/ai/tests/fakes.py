"""§13 names `packages/ai/tests/fakes.py` as the FakeModel home; the
implementation lives in the installable `tamtree_ai.testing` package so
other packages' test suites (engine chaos tests, guardrails, evals) can
import it — this module keeps the normative path working."""

from tamtree_ai.testing.fakes import FakeModel, fake_token_count

__all__ = ["FakeModel", "fake_token_count"]
