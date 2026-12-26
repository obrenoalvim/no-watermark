# TODO IMPROVEMENTS

> Last updated: 2026-08-17 (cycle 7)

## Pending Changes

### Preserve ZWNJ in Persian and Indic text, and variation selectors that belong to a character
- **Category:** Feature (default-behavior change)
- **Flagged by:** Dev Sr, PO
- **What:** `clean` removes ZWNJ/ZWJ outside emoji, and every variation selector. Persian needs ZWNJ for correct spelling, Indic scripts use ZWNJ/ZWJ to choose letter forms, `U+FE0F` turns a symbol such as U+2764 into its color emoji, and the first selector after a CJK ideograph picks its glyph. Keep one selector or joiner right after a base that uses it, and still strip stacked ones.
- **Where:** `src/nowatermark/remover.py` (`clean`), next to the emoji guard and `_preserved_bidi_indices`
- **Why:** Same class as the bidi change already shipped: the tool alters legitimate text.
- **Risk:** Changes default output, and one kept character per base is a small channel a watermark could use. The README table and `test_clean_is_idempotent` need the new rule.
- **Effort:** Medium

### Trailing-whitespace stripping (SNOW steganography)
- **Category:** Feature
- **Source:** https://darkside.com.au/snow/ (SNOW tool), https://arxiv.org/html/2502.12710 (Innamark, IEEE Access 2025)
- **What:** Strip trailing spaces/tabs at the end of each line. SNOW is a decades-old, well-documented steganography technique that hides a payload in trailing whitespace, which is invisible in virtually all text renderers.
- **Where:** New function in `src/nowatermark/remover.py` (e.g. `_strip_trailing_whitespace`), called from `clean()`; new `detector.py` category `"trailing-whitespace"`.
- **Why:** Currently completely undetected — `nowatermark` only classifies individual codepoints, and this technique uses ordinary space/tab characters at an unusual *position* (line end), not a special codepoint. Real gap in the tool's stated goal of "detect and remove invisible-Unicode watermarking."
- **Risk:** Markdown uses exactly two trailing spaces at end of line as a hard line-break convention (widely used). Blanket stripping would silently break that formatting for any Markdown source passed through `clean()`. Needs either an opt-in flag (default off) or a Markdown-aware exception (skip stripping when exactly 2 trailing spaces). Product call: is breaking that convention acceptable for a tool whose whole point is "strip anything invisible," or does it need the exception?
- **Effort:** Low (the strip itself is a few lines; the design decision is what takes judgment)

### Homoglyph / lookalike-character normalization (removal, not detection)
- **Category:** Feature
- **Source:** https://bunnylab.github.io/unicode-steganography (`pyUnicodeSteganography`, "lookalike" method); confirmed as a currently-shipping technique in independent researcher Pasquale Pillitteri's text analyzer (https://pasqualepillitteri.it/en/news/10551/claude-invisible-watermark-text-c2pa, Aug 2026) and covered by BleepingComputer's survey of the August 2026 AI-watermark-remover tooling wave (https://www.bleepingcomputer.com/news/security/ai-watermark-removers-flood-the-web-almost-none-can-prove-they-work/)
- **What:** *Detection* of this (mixed-script word flagging) already shipped this cycle — see `src/nowatermark/homoglyphs.py` and `nowatermark detect`'s "possible homoglyph substitution" section. What's still open is *normalization*: automatically rewriting flagged homoglyphs back to Latin as part of `clean()`.
- **Where:** Extend `src/nowatermark/homoglyphs.py` with a confusables table (Unicode publishes an official `confusables.txt`) and a `normalize()` function; new CLI flag, e.g. `nowatermark clean --normalize-homoglyphs`.
- **Why:** Detection alone tells the user something is suspicious but doesn't fix it. Now validated as real-world-relevant, not speculative — an outside researcher's tool flags this exact class as of this week.
- **Risk:** Same as before — this changes *visible* characters, not invisible ones. It's lossy for legitimate non-Latin-script text (Russian, Greek, Serbian names/words mixed into otherwise-English prose). Detection's per-word mixed-script heuristic has a low false-positive rate (mixing scripts *within one word* is genuinely rare in legitimate text), but auto-rewriting on that signal is a bigger commitment than just flagging it — must ship opt-in only, off by default.
- **Effort:** Medium (confusables table is available pre-built from Unicode; the false-positive-avoidance heuristic is now half-done since detection already exists)

### Script-aware preservation of Hangul/Khmer/Mongolian invisible glue marks
- **Category:** Feature
- **Source:** Direct code comparison against [guillaumemeyer/watermarks-remover](https://github.com/guillaumemeyer/watermarks-remover) (`service/scripts/text_unicode.py`), the leading open-source tool in this space (13k+ stars)
- **What:** Three invisible-mark families are load-bearing in their own scripts and should only be preserved when they immediately follow a matching-script base letter, stripped otherwise: Mongolian Free Variation Selectors (U+180B–180D plus U+180F FVS4 — a fourth selector added to Unicode after the reference tool's list was written, found via a second independent tool, `mikiane/claude-watermark-cleaner`; same context-dependent rule applies), Khmer inherent vowels (U+17B4–17B5, invisible but phonemic after a Khmer consonant), and Hangul choseong/jungseong fillers (U+115F–1160, hold a jamo slot in a partial syllable block). Currently `nowatermark` does not classify any of these at all — they pass through untouched regardless of context. (Note: U+3164 HANGUL FILLER, a *different* character in the Hangul Compatibility Jamo block with no script-glue role, was resolved separately this cycle — added unconditionally to `OTHER_INVISIBLE`, not part of this context-dependent item.)
- **Where:** `src/nowatermark/detector.py` (new categories) and `src/nowatermark/remover.py` (script-context check, same shape as the existing ZWJ/ZWNJ emoji-adjacency guard: look at the preceding kept character's script, not just its identity).
- **Why:** Currently a real, if narrow, completeness gap — an isolated (non-script-adjacent) instance of one of these is exactly the kind of "technically invisible, currently unclassified" character the tool's whole premise is to catch, and the reference implementation treats them as first-class categories.
- **Risk:** Low likelihood of affecting this tool's actual userbase (requires Mongolian/Khmer/Hangul text specifically), but implementing the script-adjacency check correctly needs care to avoid breaking legitimate Korean/Khmer/Mongolian prose passed through `clean()` — same class of risk the existing emoji-guard already manages successfully, so the pattern is proven, just needs applying three more times with the right script-range tables.
- **Effort:** Medium (three narrow script-range tables plus adjacency logic mirroring the existing emoji-guard shape; the tricky part is comprehensive test coverage in scripts the maintainer may not read)
