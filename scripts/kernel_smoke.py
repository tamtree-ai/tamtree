"""§20.1 `tamtree-kernel-smoke` — the microkernel claim, falsifiable.

Boots the API + one worker with ZERO plugins registered, runs a
`Set → Wait → Set` pipeline, and asserts success. Scaffolded at P0.8 as
expected-fail (the engine lands in P1); flips to release-blocking at P1.9.
"""

import sys


def main() -> int:
    try:
        import tamtree_engine  # noqa: F401 — the kernel workflow engine

        # P1.9 replaces this stub with: boot API + worker (no plugins),
        # execute examples/kernel-smoke flow (Set -> Wait -> Set), assert
        # the run succeeds and produced items are intact.
        print("kernel-smoke: engine present but smoke flow not implemented — P1.9 wires it")
        return 1
    except ImportError:
        print("kernel-smoke: packages/engine not implemented yet (P1) — expected-fail")
        return 1


if __name__ == "__main__":
    sys.exit(main())
