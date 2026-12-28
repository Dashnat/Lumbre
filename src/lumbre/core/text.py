"""Small formatting helpers shared by the whole application."""
from __future__ import annotations

import re
import unicodedata


def fold(text: str) -> str:
    """Lower-case and strip accents, so that "Canción" matches "cancion"."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _within(a: str, b: str, limit: int) -> bool:
    """Are two words at most `limit` slips apart? Swapping two letters counts as one."""
    if abs(len(a) - len(b)) > limit:
        return False
    before, previous = None, list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            best = min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y))
            if before and j > 1 and x == b[j - 2] and a[i - 2] == y:
                best = min(best, before[j - 2] + 1)
            current.append(best)
        if min(current) > limit:
            return False
        before, previous = previous, current
    return previous[-1] <= limit


def resembling(query: str, texts: list[str]) -> list[int]:
    """Which of the folded `texts` hold something like every word typed, slips allowed.

    Short words and numbers must be exact: "2023" is not a misspelt "2024".
    """
    words = fold(query).split()
    if not words:
        return []
    tokens = [re.findall(r"[^\W_]+", text) for text in texts]
    vocabulary = {token for found in tokens for token in found}
    close: list[set[str]] = []
    for word in words:
        slips = 0 if len(word) < 4 or word.isdigit() else 1 if len(word) < 8 else 2
        close.append({
            token for token in vocabulary
            # a slip in the very first letter is rare, and checking it costs speed
            if slips and (token[0] == word[0] or token[:2] == word[1::-1])
            and any(_within(word, token[:n], slips) for n in range(len(word) - 1, len(word) + 2))
        })
    return [i for i, (text, found) in enumerate(zip(texts, tokens))
            if all(word in text or not like.isdisjoint(found) for word, like in zip(words, close))]


def human_duration(seconds: float | None) -> str:
    if seconds is None or seconds < 0:
        return ""
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def human_size(size: float | None) -> str:
    if size is None:
        return ""
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return ""


def is_text(path: str) -> bool:
    """False for file names whose bytes are not valid UTF-8 (possible on Linux)."""
    try:
        path.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True
