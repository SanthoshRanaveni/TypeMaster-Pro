"""Row-aware word filtering and practice text generation."""

from __future__ import annotations

import random
from typing import Sequence

from app.core.layouts import get_layout
from app.data.word_lists import (
    ROW_SEED_WORDS,
    load_common_words,
)


def stage_allowed_and_priority_letters(
    stage_id: int, layout_id: str = "qwerty"
) -> tuple[set[str], set[str]]:
    """Return (cumulative_allowed_letters, current_row_priority_letters) for a stage."""
    layout = get_layout(layout_id)
    home = {k.lower() for k in layout.home_keys if k.isalpha()}
    top = {k.lower() for k in layout.top_keys if k.isalpha()}
    bottom = {k.lower() for k in layout.bottom_keys if k.isalpha()}

    if stage_id <= 1:
        return home, home
    if stage_id == 2:
        return home | top, top
    # Stages 3+ include all letter rows (bottom row is priority for stage 3)
    all_alpha = home | top | bottom
    if stage_id == 3:
        return all_alpha, bottom
    return all_alpha, all_alpha


def filter_words_for_charset(
    words: Sequence[str],
    allowed_chars: set[str],
    priority_chars: set[str] | None = None,
    min_len: int = 2,
    max_len: int = 12,
) -> list[str]:
    """Filter words to those composed exclusively of allowed_chars.

    Words containing at least one priority_char are returned first/weighted,
    while preserving order stability and uniqueness.
    """
    allowed = {c.lower() for c in allowed_chars if c}
    priority = {c.lower() for c in (priority_chars or set()) if c}
    if not allowed:
        return []

    prioritized: list[str] = []
    secondary: list[str] = []
    seen: set[str] = set()

    for raw in words:
        w = raw.strip().lower()
        if not w or w in seen:
            continue
        if len(w) < min_len or len(w) > max_len:
            continue
        if all(ch in allowed for ch in w):
            seen.add(w)
            if priority and any(ch in priority for ch in w):
                prioritized.append(w)
            else:
                secondary.append(w)

    return prioritized + secondary


def get_stage_word_pool(
    stage_id: int,
    layout_id: str = "qwerty",
    seed_override: Sequence[str] | None = None,
) -> tuple[list[str], list[str]]:
    """Return (weighted_pool, priority_words) for a stage using common_words + seed fallback."""
    allowed, priority = stage_allowed_and_priority_letters(stage_id, layout_id)
    all_words = load_common_words()
    filtered = filter_words_for_charset(all_words, allowed, priority)

    seeds = list(seed_override) if seed_override is not None else list(ROW_SEED_WORDS.get(stage_id, []))
    # Also filter seed words for alpha stages when layout changes (e.g. Dvorak/AZERTY)
    if stage_id in (1, 2, 3):
        filtered_seeds = [
            w.lower() for w in seeds if all(ch in allowed for ch in w.lower())
        ]
    else:
        filtered_seeds = seeds

    # Merge seeds into pool if filtered list is small or empty
    combined: list[str] = []
    seen: set[str] = set()
    for w in filtered_seeds + filtered:
        if w not in seen:
            seen.add(w)
            combined.append(w)

    if not combined:
        combined = seeds or ["dad", "ask", "all", "fall", "salad", "flask"]

    priority_words = [
        w for w in combined if priority and any(ch in priority for ch in w.lower())
    ] or combined

    return combined, priority_words


def generate_practice_text(
    stage_id: int,
    mode: str = "words",
    word_count: int = 25,
    include_capitals: bool = False,
    include_punctuation: bool = False,
    include_numbers: bool = False,
    layout_id: str = "qwerty",
    rng: random.Random | None = None,
) -> str:
    """Generate practice text for a curriculum stage in the requested mode.

    Modes: 'words', 'pairs', 'sentences', 'endless'.
    """
    rand = rng or random.Random()
    count = max(5, min(200, int(word_count)))
    if mode == "endless":
        count = max(count, 60)

    pool, priority_words = get_stage_word_pool(stage_id, layout_id)

    def pick_word() -> str:
        # 75% weight on words containing the current row's target letters
        if priority_words and rand.random() < 0.75:
            return rand.choice(priority_words)
        return rand.choice(pool)

    tokens: list[str] = []
    if mode == "pairs":
        pairs_needed = max(3, count // 2)
        for _ in range(pairs_needed):
            tokens.append(pick_word())
            tokens.append(pick_word())
    elif mode == "sentences":
        # Group into readable 5-8 word sentence-like chunks
        remaining = count
        while remaining > 0:
            sent_len = min(remaining, rand.randint(5, 8))
            chunk = [pick_word() for _ in range(sent_len)]
            if include_capitals or stage_id >= 5:
                chunk[0] = chunk[0].capitalize()
            if include_punctuation or stage_id >= 5:
                end_mark = rand.choice([".", ".", "!", "?"])
                chunk[-1] = chunk[-1] + end_mark
            tokens.extend(chunk)
            remaining -= sent_len
        return " ".join(tokens)
    else:
        tokens = [pick_word() for _ in range(count)]

    # Apply optional modifiers
    decorated: list[str] = []
    punct_pool = [",", ".", ";", "!", "?"]
    for idx, tok in enumerate(tokens):
        w = tok
        if include_numbers and rand.random() < 0.16:
            w = str(rand.randint(10, 999))
        elif include_capitals and rand.random() < 0.25:
            w = w.capitalize()

        if include_punctuation and idx < len(tokens) - 1 and rand.random() < 0.2:
            w = w + rand.choice(punct_pool)
        elif include_punctuation and idx == len(tokens) - 1 and w[-1].isalnum():
            w = w + "."

        decorated.append(w)

    return " ".join(decorated)
