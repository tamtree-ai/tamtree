"""R13: walk a keyset-paged list endpoint to its end."""

import httpx


async def walk_pages(client: httpx.AsyncClient, url: str, *, limit: int = 2) -> list[str]:
    """Every id the list returns, fetched `limit` at a time by `next_cursor`.
    Callers compare it with the unpaged list: same ids, same order."""
    ids: list[str] = []
    cursor: str | None = None
    sep = "&" if "?" in url else "?"
    while True:
        query = f"{url}{sep}limit={limit}" + (f"&cursor={cursor}" if cursor else "")
        resp = await client.get(query)
        assert resp.status_code == 200, resp.text
        page = resp.json()
        assert len(page["items"]) <= limit
        ids += [item["id"] for item in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            return ids
