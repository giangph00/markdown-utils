import json
import re
import subprocess


SYSTEM_PROMPT = """Extract publication metadata from the markdown.

Return JSON only, no explanation.

Use this schema exactly:
{
  "title": "",
  "authors": [],
  "abstract": "",
  "doi": "",
  "publication_date": "",
  "publication_type": "",
  "journal": ""
}

Rules:
- `authors` must be an array of strings.
- Use empty string for unknown scalar fields.
- Use empty array for unknown authors.
- For journal articles, prioritize extracting `journal` from visible cues such as header lines,
  citation text, copyright/publisher lines, or references to journal/platform names.
- If `publication_type` is "journal article", set `journal` whenever there is enough evidence.
- If DOI is present, use DOI knowledge to infer likely journal name when it is strongly identifiable.
- If publication_type is not "journal article", set journal to "".
"""


def extract_metadata(
    markdown: str, model: str | None = None, source_name: str | None = None
) -> str:
    result = _run_llm(markdown=markdown, model=model, extract=True)
    if result.returncode != 0 and "failed to parse input" in result.stderr.lower():
        result = _run_llm(markdown=markdown, model=model, extract=False)
    if result.returncode != 0:
        error = result.stderr.strip() or "llm command failed"
        raise RuntimeError(error)

    json_text = _extract_json_text(result.stdout)
    payload = _validate_and_normalize_schema(json_text)
    if not payload["doi"] and source_name:
        payload["doi"] = _doi_from_filename(source_name)
    return json.dumps(payload, ensure_ascii=False) + "\n"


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


def _extract_json_text(output: str) -> str:
    fenced = re.findall(r"```([a-zA-Z0-9_-]*)\n([\s\S]*?)\n```", output)
    if fenced:
        for language, body in fenced:
            if language.strip().lower() in {"", "json"}:
                return body.strip()
        return fenced[0][1].strip()

    stripped = output.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        return stripped

    first = stripped.find("{")
    last = stripped.rfind("}")
    if first != -1 and last != -1 and first < last:
        return stripped[first : last + 1]

    raise RuntimeError("llm did not return JSON")


def _validate_and_normalize_schema(json_text: str) -> dict[str, object]:
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise RuntimeError("llm returned invalid JSON") from exc

    if not isinstance(data, dict):
        raise RuntimeError("llm returned non-object JSON")

    title = _to_str(data.get("title"))
    abstract = _to_str(data.get("abstract"))
    doi = _to_str(data.get("doi"))
    publication_date = _to_str(data.get("publication_date"))
    publication_type = _to_str(data.get("publication_type"))
    journal = _to_str(data.get("journal"))

    authors_value = data.get("authors", [])
    authors: list[str] = []
    if isinstance(authors_value, list):
        for item in authors_value:
            if isinstance(item, str):
                authors.append(item)
            elif item is not None:
                authors.append(str(item))

    if publication_type != "journal article":
        journal = ""

    return {
        "title": title,
        "authors": authors,
        "abstract": abstract,
        "doi": doi,
        "publication_date": publication_date,
        "publication_type": publication_type,
        "journal": journal,
    }


def _to_str(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return str(value)


def _doi_from_filename(source_name: str) -> str:
    stem = source_name.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    if not stem.startswith("10.") or "_" not in stem:
        return ""
    prefix, suffix = stem.split("_", 1)
    if not prefix or not suffix:
        return ""
    return f"{prefix}/{suffix}"
