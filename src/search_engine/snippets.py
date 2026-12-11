"""Build short, highlighted excerpts of a document body for result pages."""

from __future__ import annotations

from search_engine.store import TOKEN_RE, normalize, tokenize


def make_snippet(text: str, query: str, width: int = 200) -> list[tuple[str, bool]]:
    """Return an excerpt of ``text`` as ``(segment, is_match)`` pairs.

    The excerpt is centred on the first word matching a query term. Segments
    are plain text, so callers must still HTML-escape them when rendering.
    """
    terms = set(tokenize(query))
    matches = [m for m in TOKEN_RE.finditer(text) if normalize(m.group(0)) in terms]

    start = max(0, matches[0].start() - width // 4) if matches else 0
    end = start + width
    segments: list[tuple[str, bool]] = [("…", False)] if start > 0 else []
    position = start
    for match in matches:
        if match.start() < start:
            continue
        if match.end() > end:
            break
        segments.append((text[position : match.start()], False))
        segments.append((match.group(0), True))
        position = match.end()
    segments.append((text[position:end], False))
    if end < len(text):
        segments.append(("…", False))
    return [s for s in segments if s[0]]
