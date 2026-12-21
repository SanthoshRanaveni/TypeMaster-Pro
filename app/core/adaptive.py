"""Adaptive weak-key and slow-bigram drill generator."""

from __future__ import annotations

import random

from app.data.db import Database
from app.data.word_lists import load_common_words


def identify_weak_targets(
    db: Database, profile_id: int, top_keys: int = 5, top_bigrams: int = 5
) -> tuple[list[str], list[str]]:
    """Return (weak_keys, slow_bigrams) ranked from historical key/bigram stats."""
    key_rows = db.get_key_stats_list(profile_id)
    # Score keys by error rate (dominant) + normalized latency
    scored_keys: list[tuple[float, str]] = []
    for k in key_rows:
        ch = str(k["key_char"])
        if ch in (" ", "\n", "\t") or k["attempts"] < 3:
            continue
        err_rate = 100.0 - float(k["accuracy"])
        lat_penalty = float(k["avg_latency_ms"]) / 40.0
        score = err_rate * 2.5 + lat_penalty
        scored_keys.append((score, ch))
    scored_keys.sort(reverse=True)
    weak_keys = [ch for _, ch in scored_keys[:top_keys]]

    bigram_rows = db.get_slowest_bigrams(profile_id, limit=top_bigrams * 2)
    slow_bigrams = [
        str(b["bigram"])
        for b in bigram_rows
        if " " not in str(b["bigram"]) and "\n" not in str(b["bigram"])
    ][:top_bigrams]

    if not weak_keys:
        weak_keys = ["e", "r", "t", "s", "l"]
    if not slow_bigrams:
        slow_bigrams = ["th", "er", "in", "st", "qu"]
    return weak_keys, slow_bigrams


def generate_adaptive_drill(
    db: Database,
    profile_id: int,
    word_count: int = 28,
    rng: random.Random | None = None,
) -> tuple[str, list[str], list[str]]:
    """Generate a personalized drill targeting weak keys and slow bigrams."""
    rand = rng or random.Random()
    weak_keys, slow_bigrams = identify_weak_targets(db, profile_id)
    weak_lower = {k.lower() for k in weak_keys if k.isalpha()}
    all_words = load_common_words()

    # Find real English words matching weak bigrams or weak letters
    bigram_words: list[str] = []
    key_words: list[str] = []
    for w in all_words:
        if len(w) < 3 or len(w) > 10:
            continue
        if any(bg.lower() in w for bg in slow_bigrams):
            bigram_words.append(w)
        elif weak_lower and sum(1 for ch in w if ch in weak_lower) >= 2:
            key_words.append(w)

    tokens: list[str] = []
    # Start with focused rhythmic patterns for the top 2 weak keys/bigrams
    for ch in weak_keys[:2]:
        if ch.isalnum():
            tokens.append(ch * 3)
    for bg in slow_bigrams[:2]:
        tokens.append(bg)
        tokens.append(bg + bg)

    # Fill remaining with targeted real English words
    pool = bigram_words or key_words or list(all_words[:500])
    secondary = key_words or pool
    while len(tokens) < word_count:
        if rand.random() < 0.6 and bigram_words:
            tokens.append(rand.choice(bigram_words))
        else:
            tokens.append(rand.choice(secondary))

    return " ".join(tokens[:word_count]), weak_keys, slow_bigrams
