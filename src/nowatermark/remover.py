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


def clean(text: str, emoji_guard: bool = True, strip_bidi: bool = False) -> tuple[str, list[dict]]:
    result = []
    report = []
    n = len(text)
    valid_flag_tags = _valid_flag_tag_indices(text) if emoji_guard else set()
    kept_bidi = set() if strip_bidi else _preserved_bidi_indices(text)
    for i, ch in enumerate(text):
        cp = ord(ch)
        category = classify(cp)
        if category is None:
            result.append(ch)
            continue

        if i in kept_bidi:
            result.append(ch)
            continue

        if emoji_guard and cp in (ZWJ, ZWNJ):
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
