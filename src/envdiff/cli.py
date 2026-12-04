"""Compare the keys of two dotenv files without printing their values."""

import argparse
import re
import sys
from dataclasses import dataclass, field
from importlib.metadata import version
from pathlib import Path

ASSIGNMENT = re.compile(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")
QUOTES = "\"'`"


@dataclass
class EnvFile:
    keys: set[str] = field(default_factory=set)
    duplicates: list[tuple[int, str]] = field(default_factory=list)
    problems: list[tuple[int, str]] = field(default_factory=list)


def closing_quote(text: str, quote: str) -> int:
    """Index of the quote that ends a value in `text`, or -1. Backslash escapes apply in "..."."""
    escaped = False
    for index, char in enumerate(text):
        if escaped:
            escaped = False
        elif char == "\\" and quote == '"':
            escaped = True
        elif char == quote:
            return index
    return -1


def parse(text: str) -> EnvFile:
    """Collect key names, and line numbers of anything odd. Values are never stored."""
    env = EnvFile()
    # Split on newlines only: splitlines() would also split on form feeds and U+2028.
    lines = enumerate(text.split("\n"), 1)
    for number, line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not (match := ASSIGNMENT.match(line)):
            env.problems.append((number, "not a KEY=value line"))
            continue
        if (key := match.group(1)) in env.keys:
            env.duplicates.append((number, key))
        else:
            env.keys.add(key)
        value = line[match.end() :].lstrip()
        if not value or value[0] not in QUOTES:
            continue
        # A quoted value may span lines; its continuation lines are part of the value.
        quote, rest, end_line = value[0], value[1:], number
        while (end := closing_quote(rest, quote)) < 0:
            next_line = next(lines, None)
            if next_line is None:
                env.problems.append((number, f"{quote} quote is never closed"))
                break
            end_line, rest = next_line
        else:
            after = rest[end + 1 :].strip()
            if after and not after.startswith("#"):
                env.problems.append((end_line, "unexpected text after a closing quote"))
    return env


def read(parser: argparse.ArgumentParser, path: Path) -> EnvFile:
    try:
        return parse(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        parser.exit(2, f"envdiff: cannot read {path}: {exc.strerror}\n")
    except UnicodeDecodeError:
        parser.exit(2, f"envdiff: {path} is not UTF-8 text\n")


def warn(path: Path, env: EnvFile) -> None:
    for number, key in env.duplicates:
        print(f"{path}:{number}: duplicate key {key}", file=sys.stderr)
    for number, problem in env.problems:
        print(f"{path}:{number}: {problem}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="envdiff",
        description="Compare the keys of dotenv files with a reference. Values are never printed.",
        epilog="Exit status: 0 when the key sets match, 1 when they differ, 2 on errors. "
        "With --allow-extra, only missing keys count as a difference.",
    )
    parser.add_argument(
        "reference", type=Path, help="the file that lists every key, e.g. .env.example"
    )
    parser.add_argument(
        "targets", nargs="+", type=Path, metavar="target", help="the files to check, e.g. .env"
    )
    parser.add_argument(
        "--allow-extra",
        action="store_true",
        help="list keys that only the target has, but do not fail because of them",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="KEY",
        help="leave KEY out of the comparison; repeat for several keys",
    )
    parser.add_argument("--version", action="version", version=version("isumitjha-envdiff"))
    args = parser.parse_args(argv)
    reference = read(parser, args.reference)
    warn(args.reference, reference)
    expected = reference.keys - set(args.ignore)
    status = 0
    for path in args.targets:
        target = read(parser, path)
        warn(path, target)
        found = target.keys - set(args.ignore)
        missing, extra = sorted(expected - found), sorted(found - expected)
        # With several targets, say which file each line is about.
        prefix = f"{path}: " if len(args.targets) > 1 else ""
        for key in missing:
            print(f"{prefix}missing  {key}")
        for key in extra:
            print(f"{prefix}extra    {key}")
        if not missing and not extra:
            print(f"{path} has the same {len(found)} keys as {args.reference}")
        if missing or (extra and not args.allow_extra):
            status = 1
    return status


if __name__ == "__main__":
    raise SystemExit(main())
