"""Contract semver — the version plugins compile against (§17.8, §20.3)."""

from typing import Final

# 1.1.0 (P14 Phase 1): additive — `ExecutionContext.assets` + the `AssetStore`
# seam (§17.3).
# 1.2.0 (P14 T6): additive — `ToolResult.binary`, the `BinaryPutter` handle,
# and `ToolRuntime.execute`'s `binary_store` param (§17.6). Backward-compatible,
# so plugins pinned to `^1.0` still load.
CONTRACTS_VERSION: Final = "1.2.0"
