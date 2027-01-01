import unicodedata

from .detector import LINE_SEPARATOR_VARIANTS, classify, is_emoji

ZWJ = 0x200D
ZWNJ = 0x200C
TAG_BASE_EMOJI = 0x1F3F4
TAG_CHAR_LOW = 0xE0020
TAG_CHAR_HIGH = 0xE007E
TAG_CANCEL = 0xE007F
BIDI_MARKS = {0x200E, 0x200F, 0x061C}
BIDI_ISOLATE_OPENERS = {0x2066, 0x2067, 0x2068}
BIDI_EMBED_OPENERS = {0x202A, 0x202B}
BIDI_OVERRIDE_OPENERS = {0x202D, 0x202E}
PDI = 0x2069
PDF = 0x202C
TEXT_SELECTOR = 0xFE0E
EMOJI_SELECTOR = 0xFE0F
VIRAMA_CLASS = 9
KEYCAP = "\u20e3"
KEYCAP_BASES = "0123456789#*"
SYMBOLS_WITH_EMOJI_FORM = {
    0x00A9, 0x00AE, 0x203C, 0x2049, 0x2122, 0x2139, *range(0x2194, 0x219A),
    0x21A9, 0x21AA, 0x231A, 0x231B, 0x2328, 0x23CF, *range(0x23E9, 0x23F4),
    *range(0x23F8, 0x23FB), 0x24C2, 0x25AA, 0x25AB, 0x25B6, 0x25C0,
    *range(0x25FB, 0x25FF), 0x2934, 0x2935, *range(0x2B05, 0x2B08),
    0x2B1B, 0x2B1C, 0x2B50, 0x2B55, 0x3030, 0x303D, 0x3297, 0x3299,
    0x1F004, 0x1F170, 0x1F171, 0x1F17E, 0x1F17F, 0x1F202, 0x1F21A, 0x1F22F,
    0x1F237,
}


def _valid_flag_tag_indices(text: str) -> set[int]:
    """Indices belonging to a complete, well-formed subdivision-flag tag
    sequence: base flag emoji, one or more tag chars, and the terminating
    cancel tag. A naive "any tag-block char reachable by walking backward to
    a flag emoji" check (the previous approach here) would also preserve
    payload chars appended right after a real sequence's cancel tag, since
    the cancel tag is itself in the tag-block range and doesn't break that
    backward walk. Forward-scanning for exact, terminated sequences closes
    that hole."""
    valid: set[int] = set()
    i = 0
    n = len(text)
    while i < n:
        if ord(text[i]) != TAG_BASE_EMOJI:
            i += 1
            continue
        j = i + 1
        while j < n and TAG_CHAR_LOW <= ord(text[j]) <= TAG_CHAR_HIGH:
            j += 1
        if j > i + 1 and j < n and ord(text[j]) == TAG_CANCEL:
            valid.update(range(i + 1, j + 1))
            i = j + 1
        else:
            i += 1
    return valid


def _preserved_bidi_indices(text: str) -> set[int]:
    if not any(
        unicodedata.bidirectional(ch) in ("R", "AL") and ord(ch) not in BIDI_MARKS
        for ch in text
    ):
        return set()
    kept: set[int] = set()
    open_spans: list[tuple[int, str]] = []
    for i, ch in enumerate(text):
        cp = ord(ch)
        if ch in "\r\n" or cp in LINE_SEPARATOR_VARIANTS:
            open_spans.clear()
        elif cp in BIDI_MARKS:
            kept.add(i)
        elif cp in BIDI_ISOLATE_OPENERS:
            open_spans.append((i, "isolate"))
        elif cp in BIDI_EMBED_OPENERS:
            open_spans.append((i, "embed"))
        elif cp in BIDI_OVERRIDE_OPENERS:
            open_spans.append((i, "override"))
        elif cp in (PDI, PDF):
            families = {"isolate"} if cp == PDI else {"embed", "override"}
            k = next(
                (k for k in reversed(range(len(open_spans))) if open_spans[k][1] in families),
                None,
            )
            if k is not None:
                opener, family = open_spans[k]
                del open_spans[k:]
                if family != "override":
                    kept.update((opener, i))
    return kept


def _is_removed(ch: str) -> bool:
    return classify(ord(ch)) not in (None, "space-variant", "line-separator-variant")


def _is_arabic_letter(ch: str) -> bool:
    return unicodedata.category(ch).startswith("L") and unicodedata.bidirectional(ch) == "AL"


def _is_ideograph(ch: str) -> bool:
    return unicodedata.name(ch, "").startswith(
        ("CJK UNIFIED IDEOGRAPH", "CJK COMPATIBILITY IDEOGRAPH")
    )


def _preserved_script_indices(text: str, emoji_guard: bool) -> set[int]:
    kept: set[int] = set()
    next_visible = [""] * len(text)
    for i in range(len(text) - 2, -1, -1):
        next_visible[i] = next_visible[i + 1] if _is_removed(text[i + 1]) else text[i + 1]
    for i in range(1, len(text)):
        cp = ord(text[i])
        if classify(cp) not in ("format-char", "variation-selector"):
            continue
        prev = text[i - 1]
        following = next_visible[i]
        if cp in (ZWJ, ZWNJ):
            if unicodedata.combining(prev) == VIRAMA_CLASS:
                if (
                    not following
                    or following.isspace()
                    or unicodedata.category(following)[0] in "LP"
                ):
                    kept.add(i)
            elif cp == ZWNJ and following and _is_arabic_letter(following):
                j = i - 1
                while j >= 0 and unicodedata.category(text[j]).startswith("M"):
                    j -= 1
                if j >= 0 and _is_arabic_letter(text[j]):
                    kept.add(i)
            continue
        if (0xFE00 <= cp <= 0xFE02 or 0xE0100 <= cp <= 0xE01EF) and _is_ideograph(prev):
            kept.add(i)
        elif emoji_guard and cp in (TEXT_SELECTOR, EMOJI_SELECTOR):
            if is_emoji(ord(prev)) or ord(prev) in SYMBOLS_WITH_EMOJI_FORM:
                kept.add(i)
            elif cp == EMOJI_SELECTOR and prev in KEYCAP_BASES and following == KEYCAP:
                kept.add(i)
    return kept


def clean(text: str, emoji_guard: bool = True, strip_bidi: bool = False) -> tuple[str, list[dict]]:
    result = []
    report = []
    n = len(text)
    valid_flag_tags = _valid_flag_tag_indices(text) if emoji_guard else set()
    kept_bidi = set() if strip_bidi else _preserved_bidi_indices(text)
    kept_script = _preserved_script_indices(text, emoji_guard)
    for i, ch in enumerate(text):
        cp = ord(ch)
        category = classify(cp)
        if category is None:
            result.append(ch)
            continue

        if i in kept_bidi or i in kept_script:
            result.append(ch)
            continue

        if emoji_guard and cp in (ZWJ, ZWNJ) and result[-1:] not in (["\u200c"], ["\u200d"]):
            prev_cp = ord(text[i - 1]) if i > 0 else None
            next_cp = ord(text[i + 1]) if i + 1 < n else None
            if (prev_cp is not None and is_emoji(prev_cp)) or (
                next_cp is not None and is_emoji(next_cp)
            ):
                result.append(ch)
                continue

        if emoji_guard and category == "tag-block" and i in valid_flag_tags:
            result.append(ch)
            continue

        if category == "space-variant":
            result.append(" ")
        elif category == "line-separator-variant":
            result.append("\n")
        report.append({"codepoint": f"U+{cp:04X}", "category": category})

    return "".join(result), report
