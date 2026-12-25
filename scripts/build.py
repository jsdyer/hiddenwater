#!/usr/bin/env python3
"""Build a browser tool using Python's standard library; no network required."""
import gzip
from html import escape
from case_page import render_case
from fishway_pages import build_fishways
import json
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def metadata(root=ROOT):
    tool = json.loads((root / "tool.json").read_text(encoding="utf-8"))
    required = {"id", "title", "description", "category", "tags", "icon", "url", "source", "hosting", "access"}
    if not isinstance(tool, dict) or not required <= set(tool) <= required | {"data_info", "result_directory"}:
        raise ValueError("tool.json has missing or unknown fields")
    for key in required - {"tags"}:
        if not isinstance(tool[key], str) or not tool[key].strip():
            raise ValueError(f"tool.json: {key} must be a nonempty string")
    if not SLUG.fullmatch(tool["id"]) or tool["url"] != f'/{tool["id"]}/' or tool["hosting"] != "project":
        raise ValueError("Use a lowercase tool ID, matching /id/ URL and project hosting")
    if not isinstance(tool["tags"], list) or not all(isinstance(t, str) and t.strip() for t in tool["tags"]):
        raise ValueError("tags must be an array of nonempty strings")
    if tool["access"] != "browser":
        raise ValueError("This starter produces an immediately usable browser tool; use access: browser")
    source = urlsplit(tool["source"])
    if source.scheme != "https" or not source.hostname or source.username is not None or any(c.isspace() for c in tool["source"]) or "\\" in tool["source"]:
        raise ValueError("source must be an HTTPS URL without credentials or whitespace")
    return tool


def build(root=ROOT):
    tool = metadata(root)
    output = root / "dist"
    if output.is_symlink():
        raise ValueError("dist must not be a symlink")
    web = root / "web"
    if web.is_symlink() or any(p.is_symlink() for p in web.rglob("*")):
        raise ValueError("web/ must not contain symlinks")
    with tempfile.TemporaryDirectory(prefix="coolcode-tool-") as temporary:
        stage = Path(temporary) / "site"
        shutil.copytree(web, stage)
        archive = stage / "data/water.json.gz"
        with gzip.open(archive, "rb") as source, archive.with_suffix("").open("wb") as target:
            shutil.copyfileobj(source, target)
        with archive.with_suffix("").open(encoding="utf-8") as water:
            snapshot = json.load(water)
        crossing = json.loads((stage / "data/crossing.json").read_text())
        summary = {"crossing_retrieved": crossing["retrieved"], "retrieved_at": snapshot["retrieved_at"], "segments": len(snapshot["features"])}
        (stage / "data/status.json").write_text(json.dumps(summary) + "\n", encoding="utf-8")
        archive.unlink()
        index = stage / "index.html"
        page = index.read_text(encoding="utf-8").replace("{{CROSSING_CASE}}", render_case(crossing))
        for token, key in {"TITLE": "title", "DESCRIPTION": "description", "TOOL_ID": "id", "SOURCE_URL": "source"}.items():
            placeholder = "{{" + token + "}}"
            if placeholder not in page:
                raise ValueError(f"Missing template placeholder: {placeholder}")
            page = page.replace(placeholder, escape(tool[key], quote=True))
        if re.search(r"\{\{[A-Z_]+\}\}", page):
            raise ValueError("Unresolved template placeholder in web/index.html")
        index.write_text(page, encoding="utf-8")
        if tool['id'] == 'hiddenwater' and tool['source'] == 'https://github.com/jsdyer/hiddenwater':
            build_fishways(root, stage)
        (stage / ".nojekyll").touch()
        from browser_copy import publish
        publish(stage)
        if output.exists():
            shutil.rmtree(output)
        shutil.copytree(stage, output)
    print(f'Built dist/ for {tool["id"]}')


if __name__ == "__main__":
    try:
        build()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Build failed: {exc}")
