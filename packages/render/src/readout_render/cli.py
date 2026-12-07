"""Render an auditable decision document from a persisted run."""

from pathlib import Path
from typing import NoReturn

import typer

from readout_render.renderer import ROOT, render_manifest

app = typer.Typer(no_args_is_help=True)


def _fail(message: str) -> NoReturn:
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(code=1)


def _absent_sqlite_file(url: str) -> Path | None:
    """Name the file a SQLite URL points at when it is absent, because opening creates it."""
    from sqlalchemy.engine import make_url

    parsed = make_url(url)
    if parsed.get_backend_name() != "sqlite" or parsed.query:
        return None
    if not parsed.database or parsed.database == ":memory:":
        return None
    path = Path(parsed.database)
    return None if path.exists() else path


@app.command()
def render(key: str, database_url: str | None = None, output: Path | None = None) -> None:
    """Write KEY.md and KEY.html from the latest stored analysis run.

    Reads --database-url, READOUT_DATABASE_URL or DATABASE_URL, else artifacts/readout.db.

    Writes to --output, else readouts. Both defaults sit in the repository, not the cwd.
    """
    from readout_api.repository import NotFoundError, Repository
    from readout_api.repository import database_url as configured_database_url

    url = database_url or configured_database_url(
        default="sqlite:///" + (ROOT / "artifacts" / "readout.db").as_posix()
    )
    absent = _absent_sqlite_file(url)
    if absent is not None:
        _fail(
            f"database {absent} does not exist; restore it with "
            f"uv run python -m scripts.restore_evidence --target {absent}"
        )
    repository = Repository(url)
    try:
        try:
            manifest = repository.latest_manifest(key)
        except NotFoundError as error:
            _fail(str(error))
        documents = render_manifest(manifest)
        target = output or ROOT / "readouts"
        target.mkdir(parents=True, exist_ok=True)
        for extension, name in [("md", "markdown"), ("html", "html")]:
            path = target / f"{key}.{extension}"
            path.write_text(documents[name], encoding="utf-8", newline="\n")
            typer.echo(str(path))
    finally:
        repository.close()


@app.callback()
def main() -> None:
    """Health first. Evidence before decisions."""
