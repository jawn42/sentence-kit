"""Run the offline CLI with an isolated Python interpreter."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def cli(*args, stdin=""):
    return subprocess.run([sys.executable, "-I", "-B", "-S", str(ROOT), *args],
                          input=stdin, capture_output=True, text=True, timeout=15)
