import argparse
import asyncio
import json
import sys
from pathlib import Path

from .contracts import TOOLS
from .tools import call


def client_config():
    """Select a stable target for a source directory, compressed ZIP, or installation."""
    root = Path(__file__).resolve().parent.parent
    if root.is_file() or ((root / "__main__.py").is_file() and (root / "pyproject.toml").is_file()):
        args = [str(root), "serve"]
    else:
        args = ["-m", "sentencekit", "serve"]
    return {"mcpServers": {"sentencekit": {"command": sys.executable, "args": args}}}


def main():
    parser = argparse.ArgumentParser(prog="SentenceKit", description="Build or check English sentences locally.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="Run examples using the local engine.")
    commands.add_parser("serve", help="Start the FastMCP stdio server. Install requirements.txt first.")
    commands.add_parser("config", help="Print a local MCP config using this interpreter and path.")
    commands.add_parser("schema", help="Print the tool descriptions and JSON input schemas.")
    command = commands.add_parser("check", help="Check a sentence or passage. Use - to read stdin.")
    command.add_argument("text")
    command.add_argument("--profile", choices=["everyday", "procedure"], default="everyday")
    command.add_argument("--previous-text", help="Preceding text for pronoun context only.")
    command.add_argument("--style-checks", action=argparse.BooleanOptionalAction, default=True,
                         help="Include style prompts (on by default).")
    for name, doc in (("make", "Make a sentence"), ("check-json", "Check with all options")):
        command = commands.add_parser(name, help=doc + " using JSON arguments or - for stdin.")
        command.add_argument("args")
    args = parser.parse_args()
    try:
        if args.command == "demo":
            from .examples.replay import main as replay
            replay()
            return 0
        if args.command == "serve":
            from .server import serve
            asyncio.run(serve())
            return 0
        if args.command == "config":
            result = client_config()
        elif args.command == "schema":
            result = list(TOOLS.values())
        elif args.command == "check":
            text = sys.stdin.read() if args.text == "-" else args.text
            options = {"previous_text": args.previous_text} if args.previous_text is not None else {}
            result = call("check_sentence", {"text": text, "profile": args.profile,
                                             "style_checks": args.style_checks, **options})
        else:
            raw = sys.stdin.read() if args.args == "-" else args.args
            name = "make_sentence" if args.command == "make" else "check_sentence"
            result = call(name, json.loads(raw))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except ModuleNotFoundError as exc:
        if exc.name not in {"fastmcp", "mcp"}:
            raise
        print('Install the server dependencies with python -m pip install "fastmcp>=3.4.18,<4" "mcp>=1.29,<2"', file=sys.stderr)
    except (ValueError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
    except KeyboardInterrupt:
        return 130
    return 2


if __name__ == "__main__":
    sys.exit(main())
