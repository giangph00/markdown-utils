from pathlib import Path

import click

from markdown_utils.correct import correct_markdown
from markdown_utils.extract_meta import extract_metadata


@click.group()
def cli() -> None:
    """Utilities for OCR markdown cleanup and metadata extraction."""


@cli.command()
@click.option("-m", "--model", help="Model id to pass through to llm")
@click.argument("file", type=click.Path(exists=True, path_type=Path))
def correct(file: Path, model: str | None) -> None:
    """Fix heading levels in markdown and write to stdout."""
    source = file.read_text(encoding="utf-8")
    try:
        click.echo(correct_markdown(source, model=model), nl=False)
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc


@cli.command("extract-meta")
@click.option("-m", "--model", help="Model id to pass through to llm")
@click.argument("file", type=click.Path(exists=True, path_type=Path))
def extract_meta(file: Path, model: str | None) -> None:
    """Extract metadata as JSON and write to stdout."""
    source = file.read_text(encoding="utf-8")
    try:
        click.echo(
            extract_metadata(source, model=model, source_name=file.name), nl=False
        )
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc
