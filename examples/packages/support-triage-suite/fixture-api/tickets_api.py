"""A fixture ticket API for the declarative knowledge source (G12).

The declarative tier's worked reference — `template/knowledge-sources/
acme-tickets.yaml` — has to be *runnable* in CI to be worth anything, and E1's
design constraint for these examples is **zero external credentials**. So the
package ships the endpoint it reads, the same way it already ships the MCP server
its crew binds to.

Deliberately stdlib-only and ~100 lines: it is a fixture, not a product. It
serves cursor-paginated JSON and accepts any bearer token, which is enough to
exercise every feature the reference demonstrates — templated params, credential
auth, cursor pagination, `record_path` extraction, and record mapping.

    python tickets_api.py [--port 8099]
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

# Three pages of two, so pagination is exercised rather than merely configured:
# a single-page fixture would pass with the cursor wiring entirely broken.
PAGE_SIZE = 2

_TICKETS: list[dict[str, object]] = [
    {
        "id": "T-2001",
        "subject": "Desk arrived with a wobbly leg",
        "body": "The standing desk shipped fast but the left leg does not lock.",
        "status": "open",
        "priority": "high",
        "html_url": "https://support.example/tickets/T-2001",
    },
    {
        "id": "T-2002",
        "subject": "How do I change my plan?",
        "body": "I want to move from the monthly plan to annual billing.",
        "status": "open",
        "priority": "low",
        "html_url": "https://support.example/tickets/T-2002",
    },
    {
        "id": "T-2003",
        "subject": "Monitor arm missing a bolt",
        "body": "Package was complete except for one M6 bolt in the clamp kit.",
        "status": "pending",
        "priority": "medium",
        "html_url": "https://support.example/tickets/T-2003",
    },
    {
        "id": "T-2004",
        "subject": "Chair squeaks under load",
        "body": "The ergo chair squeaks audibly when reclining past halfway.",
        "status": "closed",
        "priority": "medium",
        "html_url": "https://support.example/tickets/T-2004",
    },
    {
        "id": "T-2005",
        "subject": "Invoice VAT number is wrong",
        "body": "Our VAT id changed last quarter and invoices still show the old one.",
        "status": "open",
        "priority": "high",
        "html_url": "https://support.example/tickets/T-2005",
    },
]


def page(cursor: str | None) -> dict[str, object]:
    """One page plus the cursor for the next, or `null` at the end."""
    start = int(cursor) if cursor else 0
    items = _TICKETS[start : start + PAGE_SIZE]
    nxt = start + PAGE_SIZE
    return {
        "data": {"items": items},
        "meta": {"next_cursor": str(nxt) if nxt < len(_TICKETS) else None},
    }


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # BaseHTTPRequestHandler dispatches on this exact name
        parsed = urlparse(self.path)
        if "/tickets" not in parsed.path:
            self._json(404, {"error": "no such endpoint"})
            return
        # Any bearer token is accepted — the point is that the *source* declares
        # and sends a credential, not that this fixture validates one. Its absence
        # is still a 401, so a source that forgets `auth` fails loudly.
        if not self.headers.get("Authorization", "").startswith("Bearer "):
            self._json(401, {"error": "missing bearer token"})
            return
        cursor = parse_qs(parsed.query).get("cursor", [None])[0]
        self._json(200, page(cursor))

    def _json(self, status: int, body: dict[str, object]) -> None:
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:
        """Quiet by default — the journey's own output is the signal."""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8099)
    args = parser.parse_args()
    print(f"tickets fixture API on http://127.0.0.1:{args.port}")
    HTTPServer(("127.0.0.1", args.port), _Handler).serve_forever()


if __name__ == "__main__":
    main()
