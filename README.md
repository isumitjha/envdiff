# envdiff

[![CI](https://github.com/isumitjha/envdiff/actions/workflows/ci.yml/badge.svg)](https://github.com/isumitjha/envdiff/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Check that your `.env` has every key listed in `.env.example` (and nothing it shouldn't) without printing a single secret. `envdiff` reads key names only. Values are never stored, compared or printed, so the output is safe to paste into an issue or leave in a CI log.

## Install

Requires Python 3.13+. No third-party dependencies.

```sh
uv tool install git+https://github.com/isumitjha/envdiff
```

## Usage

```console
$ envdiff .env.example .env
.env:14: duplicate key DATABASE_URL
missing  STRIPE_WEBHOOK_SECRET
extra    LEGACY_API_TOKEN
$ echo $?
1
```

The first file is the reference (usually the committed `.env.example`); every file after it is checked against it. Differences go to stdout. Warnings about the files themselves (duplicate keys, lines that are not `KEY=value`, a quote that is never closed) go to stderr with a line number, never the line's content.

### In CI

```yaml
- run: uvx --from git+https://github.com/isumitjha/envdiff envdiff .env.example .env.ci
```

Local files often carry a few keys of their own, such as a debug flag. `--allow-extra` still lists them but only fails on keys that are missing:

```console
$ envdiff .env.example .env --allow-extra
extra    DEBUG_SQL
$ echo $?
0
```

Check every environment in one step. With more than one file, each line says which file it is about:

```console
$ envdiff .env.example .env.staging .env.production
.env.staging has the same 12 keys as .env.example
.env.production: missing  SENTRY_DSN
```

Keys that the platform sets for you (`PORT` on many hosts, `DYNO` on Heroku) can be left out of the comparison entirely:

```sh
envdiff .env.example .env --ignore PORT --ignore DYNO
```

| Exit code | Meaning |
| --------- | ------- |
| 0 | Every file has the same keys as the reference (with `--allow-extra`: no key is missing) |
| 1 | Keys are missing or extra in at least one file |
| 2 | A file could not be read, or is not UTF-8 |

## Supported syntax

- `KEY=value`, `KEY = value`, `export KEY=value`, and empty values (`KEY=`)
- Comments (`# …`) and blank lines
- Values in `"…"`, `'…'` or `` `…` `` quotes, including values that span several lines, such as certificates; `\"` does not end a double-quoted value
- A UTF-8 byte order mark at the start of the file

Keys must start with a letter or underscore and contain only letters, digits and underscores.

Multiline values must be quoted. In an unquoted one, a continuation line that happens to look like `NAME=…` would be read as a key, and key names are printed. Base64 data ending in `==` is the usual case.

## Development

```sh
uv sync
uv run ruff check . && uv run ruff format --check . && uv run ty check
uv run pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE)
