# Changelog

Notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0]

### Added

- Several target files can be checked against one reference in a single run.
- `--ignore KEY` leaves a key out of the comparison on both sides.
- `--allow-extra` lists keys that only the target has without failing because of them.

## [0.1.0]

### Added

- Compare the key sets of a reference and a target dotenv file; values are never stored or printed.
- Quoted values (double, single or backtick quotes) may span several lines; their contents are never parsed as keys.
- Report duplicate keys, invalid lines, unclosed quotes and text after a closing quote, by line number only.
- Exit codes for CI: 0 when keys match, 1 when they differ, 2 when a file cannot be read.
