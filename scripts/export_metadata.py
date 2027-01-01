"""Refresh checked-in metadata for pip and standalone ZIP users (Python 3.11+)."""
import json
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parents[1]


def main():
    with (ROOT / "pyproject.toml").open("rb") as source:
        project = tomllib.load(source)["project"]
    dependencies = project["dependencies"]
    (ROOT / "requirements.txt").write_text(
        "# Generated from pyproject.toml by make metadata.\n" + "\n".join(dependencies) + "\n", encoding="utf-8")
    (ROOT / "sentencekit/version.py").write_text(
        '"""Generated from pyproject.toml by make metadata."""\n\n'
        f'__version__ = {json.dumps(project["version"])}\n'
        f'SERVER_DEPENDENCIES = {tuple(dependencies)!r}\n', encoding="utf-8")


if __name__ == "__main__":
    main()
