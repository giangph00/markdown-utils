import json
import subprocess
from pathlib import Path

from click.testing import CliRunner

from markdown_utils.cli import cli


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_extract_meta_pipes_to_llm_and_outputs_valid_json(monkeypatch: object) -> None:
    runner = CliRunner()
    sample_path = FIXTURES_DIR / "sample.md"
    calls: dict[str, object] = {}

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls["args"] = args
        calls["kwargs"] = kwargs
        return subprocess.CompletedProcess(
            args[0],
            0,
            stdout='Reasoning\n```json\n{"title":"T","authors":["A"],"abstract":"X","doi":"","publication_date":"","publication_type":"journal article"}\n```\n',
            stderr="",
        )

    monkeypatch.setattr("markdown_utils.extract_meta.subprocess.run", fake_run)

    result = runner.invoke(cli, ["extract-meta", str(sample_path)])

    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["title"] == "T"
    assert parsed["authors"] == ["A"]
    assert parsed["journal"] == ""
    assert set(parsed.keys()) == {
        "title",
        "authors",
        "abstract",
        "doi",
        "publication_date",
        "publication_type",
        "journal",
    }

    command = calls["args"][0]
    assert isinstance(command, list)
    assert command[0] == "llm"
    assert "-x" in command
    assert "--system" in command

    kwargs = calls["kwargs"]
    source_markdown = sample_path.read_text(encoding="utf-8")
    assert kwargs["input"] == source_markdown


def test_extract_meta_includes_model_when_provided(monkeypatch: object) -> None:
    runner = CliRunner()
    sample_path = FIXTURES_DIR / "sample.md"
    calls: dict[str, object] = {}

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls["args"] = args
        calls["kwargs"] = kwargs
        return subprocess.CompletedProcess(
            args[0],
            0,
            stdout='{"title":"T","authors":[],"abstract":"","doi":"","publication_date":"","publication_type":"","journal":""}',
            stderr="",
        )

    monkeypatch.setattr("markdown_utils.extract_meta.subprocess.run", fake_run)

    result = runner.invoke(cli, ["extract-meta", "-m", "gpt-5", str(sample_path)])

    assert result.exit_code == 0
    command = calls["args"][0]
    assert isinstance(command, list)
    assert command[:4] == ["llm", "-x", "-m", "gpt-5"]


def test_extract_meta_retries_without_extract_when_parse_fails(
    monkeypatch: object,
) -> None:
    runner = CliRunner()
    sample_path = FIXTURES_DIR / "sample.md"
    calls: list[list[str]] = []

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        command = args[0]
        assert isinstance(command, list)
        calls.append(command)
        if "-x" in command:
            return subprocess.CompletedProcess(
                command,
                1,
                stdout="",
                stderr="Failed to parse input at pos 13",
            )
        return subprocess.CompletedProcess(
            command,
            0,
            stdout='{"title":"T","authors":[],"abstract":"","doi":"","publication_date":"","publication_type":"","journal":""}',
            stderr="",
        )

    monkeypatch.setattr("markdown_utils.extract_meta.subprocess.run", fake_run)

    result = runner.invoke(cli, ["extract-meta", str(sample_path)])

    assert result.exit_code == 0
    assert len(calls) == 2
    assert "-x" in calls[0]
    assert "-x" not in calls[1]


def test_extract_meta_real_fixture_outputs_schema(monkeypatch: object) -> None:
    runner = CliRunner()
    sample_path = FIXTURES_DIR / "10.1007_s10584-012-0561-y.md"

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args[0],
            0,
            stdout='```json\n{"title":"Climate change impacts on sugarcane attainable yield in southern Brazil","authors":["Fabio R. Marin"],"abstract":"This study evaluated the effects of climate change on sugarcane yield.","doi":"10.1007/s10584-012-0561-y","publication_date":"2012-08-25","publication_type":"journal article","journal":"Climatic Change"}\n```',
            stderr="",
        )

    monkeypatch.setattr("markdown_utils.extract_meta.subprocess.run", fake_run)

    result = runner.invoke(cli, ["extract-meta", str(sample_path)])

    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["doi"] == "10.1007/s10584-012-0561-y"
    assert parsed["publication_type"] == "journal article"


def test_extract_meta_falls_back_to_doi_from_filename(monkeypatch: object) -> None:
    runner = CliRunner()
    sample_path = FIXTURES_DIR / "10.1007_s10584-012-0561-y.md"

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args[0],
            0,
            stdout='{"title":"X","authors":[],"abstract":"","doi":"","publication_date":"","publication_type":"journal article","journal":""}',
            stderr="",
        )

    monkeypatch.setattr("markdown_utils.extract_meta.subprocess.run", fake_run)

    result = runner.invoke(cli, ["extract-meta", str(sample_path)])

    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["doi"] == "10.1007/s10584-012-0561-y"
