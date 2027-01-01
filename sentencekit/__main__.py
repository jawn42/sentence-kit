import argparse
import json
import sys
from pathlib import Path

from .tools import SAFE_TOOLS
from .tools.check_sentence import CHECK_SENTENCE
from .tools.make_sentence import MAKE_SENTENCE
from .version import SERVER_DEPENDENCIES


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
    command = commands.add_parser("check", help="Check a sentence or passage. Use - to read stdin.",
                                  description=CHECK_SENTENCE.description)
    fields = CHECK_SENTENCE.input_schema["properties"]
    command.add_argument("text", help=fields["text"]["description"])
    command.add_argument("--profile", choices=fields["profile"]["enum"], default=fields["profile"]["default"],
                         help=fields["profile"]["description"])
    command.add_argument("--previous-text", help=fields["previous_text"]["description"])
    command.add_argument("--style-checks", action=argparse.BooleanOptionalAction,
                         default=fields["style_checks"]["default"], help=fields["style_checks"]["description"])
    for name, tool in (("make", MAKE_SENTENCE), ("check-json", CHECK_SENTENCE)):
        command = commands.add_parser(name, help=tool.description, description=tool.description)
        command.add_argument("args", help="JSON arguments or - for stdin.")
        command.set_defaults(tool=tool)
    args = parser.parse_args()
    try:
        if args.command == "demo":
            from .examples.replay import main as replay
            replay()
            return 0
        if args.command == "serve":
            from .server import main as run_server
            run_server()
            return 0
        if args.command == "config":
            result = client_config()
        elif args.command == "schema":
            result = [tool.describe() for tool in SAFE_TOOLS.values()]
        elif args.command == "check":
            text = sys.stdin.read() if args.text == "-" else args.text
            options = {"previous_text": args.previous_text} if args.previous_text is not None else {}
            result = CHECK_SENTENCE.invoke({"text": text, "profile": args.profile,
                                             "style_checks": args.style_checks, **options})
        else:
            raw = sys.stdin.read() if args.args == "-" else args.args
            result = args.tool.invoke(json.loads(raw))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except ModuleNotFoundError as exc:
        if exc.name not in {"fastmcp", "mcp"}:
            raise
        packages = " ".join(json.dumps(dependency) for dependency in SERVER_DEPENDENCIES)
        print(f"Install the server dependencies with python -m pip install {packages}", file=sys.stderr)
    except (ValueError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
    except KeyboardInterrupt:
        return 130
    return 2


if __name__ == "__main__":
    sys.exit(main())
