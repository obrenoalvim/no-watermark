# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- `nowatermark detect`/`clean` CLI for invisible-Unicode watermark scanning and removal (zero-width chars, variation selectors, Unicode tag-block, anomalous Zs spaces, line-separator variants, Private Use Area, bidi/format controls).
- Emoji-adjacency guard so ZWJ/ZWNJ and flag-emoji tag sequences survive `clean` by default (`--no-emoji-guard` to disable).
- Heuristic homoglyph detection: `detect` flags words mixing Latin with visually-identical Cyrillic/Greek letters (detection only, never affects exit code).
- `skill/SKILL.md` packaging this as an agent skill, with a `stop-slop` dependency for stylistic AI-writing tells and a validated humanization checklist.
- `scripts/verify_humanization.py` dev harness to check cleaned text against independent AI-text detectors.
- Portuguese translations of README and CONTRIBUTING.
- `--strip-bidi` flag on `clean` to remove every bidi control, including those used in right-to-left text.

### Changed
- `clean` keeps one joiner or variation selector right after a base that uses it: ZWNJ between Arabic-script letters (Persian), ZWJ/ZWNJ after an Indic virama, emoji and text selectors, keycaps and CJK ideograph variants. A second one in a row is removed. One hidden character per base can therefore survive.
- `clean` keeps correctly paired bidi marks, isolates and embeddings in text with right-to-left characters (Arabic, Hebrew, Persian, Urdu), so mixed-direction text keeps its order. Overrides and orphaned controls are still removed.

### Fixed
- Piped input and printed output use UTF-8 on every system. On Windows, accents came out broken and an emoji stopped the program with an error.
- `clean` keeps the line endings of the file. On Windows, `\n` turned into `\r\n`.
- Flag-emoji tag-sequence preservation now validates complete, terminated sequences instead of a backward walk, closing a hole where payload characters appended right after a legitimate sequence's cancel tag were also preserved.
