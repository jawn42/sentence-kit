"""Check the public launch paths and standalone source distribution."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from sentencekit import __version__, check_sentence
from sentencekit.version import SERVER_DEPENDENCIES

ROOT = Path(__file__).resolve().parents[1]


class PackageTests(unittest.TestCase):
    def test_metadata(self):
        project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{__version__}"', project)
        requirements = list(SERVER_DEPENDENCIES)
        if sys.version_info >= (3, 11):
            import tomllib
            self.assertEqual(requirements, tomllib.loads(project)["project"]["dependencies"])
        else:
            for requirement in requirements:
                self.assertIn(f'"{requirement}"', project)
        export = ROOT / "requirements.txt"
        if export.exists():
            lines = export.read_text(encoding="utf-8").splitlines()
            self.assertEqual([line for line in lines if line and not line.startswith("#")], requirements)

    def test_source_and_zip_from_another_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "sentence kit.zip"
            with ZipFile(archive, "w") as out:
                out.write(ROOT / "__main__.py", "__main__.py")
                for path in (ROOT / "sentencekit").rglob("*"):
                    if path.suffix in {".json", ".py"}:
                        out.write(path, path.relative_to(ROOT))

            for target in (ROOT, archive):
                with self.subTest(target=target):
                    def invoke(*args, target=target):
                        return subprocess.check_output(
                            [sys.executable, "-S", str(target), *args], cwd=directory, text=True)

                    self.assertIn("make_sentence", invoke("demo"))
                    config = json.loads(invoke("config"))["mcpServers"]["sentencekit"]
                    self.assertEqual(config["args"], [str(target.resolve()), "serve"])
                    draft = "Experts say costs fell."
                    self.assertEqual(json.loads(invoke("check", draft, "--style-checks")),
                                     check_sentence(draft, style_checks=True))
