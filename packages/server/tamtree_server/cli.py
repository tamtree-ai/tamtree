"""`tamtree` CLI (§18.2). P0.7 subset: `tamtree api [--reload]`, `tamtree db upgrade`.

Worker/webhook/orchestrator roles land at P1.3+; `seed --dev` at P2.9.
"""

import argparse
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def _db_upgrade() -> None:
    from alembic import command
    from alembic.config import Config

    from tamtree_server.settings import Settings

    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", Settings().database_url)
    command.upgrade(config, "head")


def _run_api(host: str, port: int, reload: bool) -> None:
    import uvicorn

    uvicorn.run("tamtree_server.app:app", host=host, port=port, reload=reload)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tamtree")
    subparsers = parser.add_subparsers(dest="command", required=True)

    api = subparsers.add_parser("api", help="run the REST + SSE API")
    api.add_argument("--host", default="127.0.0.1")
    api.add_argument("--port", type=int, default=8000)
    api.add_argument("--reload", action="store_true")

    db = subparsers.add_parser("db", help="database operations")
    db_sub = db.add_subparsers(dest="db_command", required=True)
    db_sub.add_parser("upgrade", help="apply Alembic migrations to head")

    args = parser.parse_args(argv)
    if args.command == "api":
        _run_api(args.host, args.port, args.reload)
    elif args.command == "db" and args.db_command == "upgrade":
        _db_upgrade()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
