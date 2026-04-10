# markdown-utils

A CLI tool for correcting and extracting metadata from markdown files produced by marker-pdf (PDF-to-markdown OCR).

## Purpose

marker-pdf often produces markdown with structural errors. This tool corrects those errors and extracts metadata for downstream processing (e.g. ingestion into SQLite via `sqlite-utils`).

## CLI structure

Built with **Click** (following Simon Willison's conventions). Two subcommands:

- `markdown-utils correct <file>` — fix heading levels, output corrected markdown to stdout
- `markdown-utils extract-meta <file>` — extract metadata as JSON to stdout

## Model handling

No default model is hardcoded. If `-m/--model` is provided, pass it to `llm` via `-m`. 
If omitted, let `llm` use its own configured default.


## Key dependency: `llm` CLI

All LLM calls go through the [`llm` CLI tool](https://llm.datasette.io/). Do not call model APIs directly.

## Heading correction logic

Section numbering (1, 2, 2.1, 2.1.1 etc.) is always preserved by OCR even when heading markdown levels are wrong. Use the numbering depth to infer correct heading level:

- Top-level sections (1, 2, 3...) → `##`
- First sub-level (2.1, 2.2...) → `###`
- Second sub-level (2.1.1, 2.1.2...) → `####`
- Document title (no number) → `#`

## Testing

- Use **red/green TDD** — write tests first, confirm they fail, then implement
- Run tests with `uv run pytest`
- Include the sample file `tests/fixtures/sample.md` for integration tests. Explore it to understand the kinds of errors to correct
- Use "./tmp" to put any temporary artifacts needed for testing

## Output conventions

- Always output to stdout (pipeable)
- Errors to stderr
- JSON output (extract-meta) must be valid, parseable JSON

## Metadata schema (extract-meta output)

{
  "title": "",
  "authors": [],
  "abstract": "",
  "doi": "",
  "publication_date": "",
  "publication_type": ""  // e.g. "journal article", "book", "conference paper"
  "journal": "" // if publication_type is journal article
}

