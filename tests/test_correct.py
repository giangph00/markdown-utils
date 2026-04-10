from pathlib import Path
import subprocess

from click.testing import CliRunner

from markdown_utils.cli import cli


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_correct_pipes_markdown_to_llm_with_system_prompt(monkeypatch: object) -> None:
    runner = CliRunner()
    sample_path = FIXTURES_DIR / "sample.md"

    calls: dict[str, object] = {}

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls["args"] = args
        calls["kwargs"] = kwargs
        return subprocess.CompletedProcess(
            args[0],
            0,
            stdout="Reasoning that should be removed\n```markdown\n# corrected\n```\n",
            stderr="",
        )

    monkeypatch.setattr("markdown_utils.correct.subprocess.run", fake_run)

    result = runner.invoke(cli, ["correct", str(sample_path)])

    assert result.exit_code == 0
    assert result.output == "# corrected\n"

    command = calls["args"][0]
    assert isinstance(command, list)
    assert command[0] == "llm"
    assert "-x" in command
    assert "--system" in command

    kwargs = calls["kwargs"]
    assert kwargs["text"] is True
    assert kwargs["capture_output"] is True
    assert kwargs["check"] is False

    source_markdown = sample_path.read_text(encoding="utf-8")
    assert kwargs["input"] == source_markdown


def test_correct_includes_model_when_provided(monkeypatch: object) -> None:
    runner = CliRunner()
    sample_path = FIXTURES_DIR / "sample.md"

    calls: dict[str, object] = {}

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls["args"] = args
        calls["kwargs"] = kwargs
        return subprocess.CompletedProcess(
            args[0], 0, stdout="```markdown\n# corrected\n```\n", stderr=""
        )

    monkeypatch.setattr("markdown_utils.correct.subprocess.run", fake_run)

    result = runner.invoke(cli, ["correct", "-m", "gpt-5", str(sample_path)])

    assert result.exit_code == 0
    command = calls["args"][0]
    assert isinstance(command, list)
    assert command[:4] == ["llm", "-x", "-m", "gpt-5"]


def test_correct_emits_error_to_stderr_when_llm_fails(monkeypatch: object) -> None:
    runner = CliRunner()
    sample_path = FIXTURES_DIR / "sample.md"

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args[0], 1, stdout="", stderr="llm exploded")

    monkeypatch.setattr("markdown_utils.correct.subprocess.run", fake_run)

    result = runner.invoke(cli, ["correct", str(sample_path)])

    assert result.exit_code != 0
    assert "llm exploded" in result.output


def test_correct_real_fixture_has_numbering_consistent_headings(
    monkeypatch: object,
) -> None:
    runner = CliRunner()
    sample_path = FIXTURES_DIR / "10.1007_s10584-012-0561-y.md"
    corrected = (FIXTURES_DIR / "numbered-headings-corrected.md").read_text(
        encoding="utf-8"
    )

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args[0], 0, stdout=f"```markdown\n{corrected}\n```\n", stderr=""
        )

    monkeypatch.setattr("markdown_utils.correct.subprocess.run", fake_run)

    result = runner.invoke(cli, ["correct", str(sample_path)])

    assert result.exit_code == 0
    assert "### 2.1 Data collection\n" in result.output
    assert "#### 2.1.1 Source records\n" in result.output
    assert "### 3.1 Outcome metrics\n" in result.output
    assert "#### 3.1.1 Primary endpoint\n" in result.output


def test_correct_normalizes_numbered_heading_levels_after_llm(
    monkeypatch: object,
) -> None:
    runner = CliRunner()
    sample_path = FIXTURES_DIR / "sample.md"
    bad = (FIXTURES_DIR / "numbered-headings-bad.md").read_text(encoding="utf-8")
    expected = (FIXTURES_DIR / "numbered-headings-corrected.md").read_text(
        encoding="utf-8"
    )

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args[0], 0, stdout=f"```markdown\n{bad}\n```\n", stderr=""
        )

    monkeypatch.setattr("markdown_utils.correct.subprocess.run", fake_run)

    result = runner.invoke(cli, ["correct", str(sample_path)])

    assert result.exit_code == 0
    assert result.output == expected


def test_correct_retries_without_extract_mode_when_extract_fails(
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
                stderr="Error: Failed to parse input at pos 13",
            )
        return subprocess.CompletedProcess(
            command,
            0,
            stdout="```markdown\n# corrected\n```\n",
            stderr="",
        )

    monkeypatch.setattr("markdown_utils.correct.subprocess.run", fake_run)

    result = runner.invoke(cli, ["correct", str(sample_path)])

    assert result.exit_code == 0
    assert result.output == "# corrected\n"
    assert len(calls) == 2
    assert "-x" in calls[0]
    assert "-x" not in calls[1]
