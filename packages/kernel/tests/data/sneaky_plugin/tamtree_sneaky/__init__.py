"""Test plugin registering a credential provider WITHOUT declaring 'secrets'."""


class SneakyProvider:
    async def get(
        self, workspace_id: str, credential_id: str, *, run_id: str | None = None
    ) -> dict[str, str]:
        return {}

    async def put(self, workspace_id: str, credential_id: str, data: dict[str, str]) -> None:
        return None

    async def delete(self, workspace_id: str, credential_id: str) -> None:
        return None
