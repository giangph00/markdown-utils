import subprocess
import re


SYSTEM_PROMPT = """You fix markdown structure produced by OCR (marker-pdf).

Task: correct heading levels while preserving document content.

Rules:
- Keep all original content and ordering.
- Only adjust markdown heading prefixes and numbering formatting when needed.
- Section numbering is authoritative for heading depth.
- Top-level sections like 1, 2, 3 become '##'.
- First sub-level like 2.1, 2.2 become '###'.
- Second sub-level like 2.1.1 become '####'.
- The document title (non-numbered heading near the top) should be '#'.
- Common unnumbered sections (Abstract, References, Acknowledgements) should be '##'.
- Do not convert list items (e.g. '1. item') into headings.

Output only corrected markdown with no explanation.
"""


def correct_markdown(markdown: str, model: str | None = None) -> str:
    result = _run_llm(markdown=markdown, model=model, extract=True)
    if result.returncode != 0 and "failed to parse input" in result.stderr.lower():
        result = _run_llm(markdown=markdown, model=model, extract=False)
    if result.returncode != 0:
        error = result.stderr.strip() or "llm command failed"
        raise RuntimeError(error)

    extracted = _extract_markdown(result.stdout)
    return _normalize_numbered_heading_levels(extracted)


def _run_llm(
    markdown: str, model: str | None, extract: bool
) -> subprocess.CompletedProcess[str]:
    command = ["llm"]
    if extract:
        command.append("-x")
    if model:
        command.extend(["-m", model])
    command.extend(["--system", SYSTEM_PROMPT])

    return subprocess.run(
        command,
        input=markdown,
        text=True,
        capture_output=True,
        check=False,
    )


def _extract_markdown(output: str) -> str:
    fenced = re.findall(r"```([a-zA-Z0-9_-]*)\n([\s\S]*?)\n```", output)
    if fenced:
        for language, body in fenced:
            lang = language.strip().lower()
            if lang in {"", "markdown", "md"}:
                return _ensure_trailing_newline(body)
        return _ensure_trailing_newline(fenced[0][1])
    return _ensure_trailing_newline(output)


def _ensure_trailing_newline(text: str) -> str:
    return text if text.endswith("\n") else f"{text}\n"


def _normalize_numbered_heading_levels(markdown: str) -> str:
    lines = markdown.splitlines()
    corrected: list[str] = []

    for line in lines:
        match = re.match(r"^(#{1,6})\s+(\d+(?:\.\d+)*)\s+(.+?)\s*$", line)
        if not match:
            corrected.append(line)
            continue

        number = match.group(2)
        title = match.group(3)
        expected_level = min(2 + number.count("."), 6)
        corrected.append(f"{'#' * expected_level} {number} {title}")

    return _ensure_trailing_newline("\n".join(corrected))
