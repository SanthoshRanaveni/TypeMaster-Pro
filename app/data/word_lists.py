"""Bundled word lists, row seed words, quotes, stories, and code snippets."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import sys


def get_app_base_dir() -> Path:
    """Resolve root directory both from source and inside a PyInstaller bundle."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent.parent.parent


@lru_cache(maxsize=1)
def load_common_words() -> tuple[str, ...]:
    """Load the bundled ~10,000 common English words list."""
    words_file = get_app_base_dir() / "app" / "data" / "common_words.txt"
    if words_file.exists():
        lines = [
            line.strip().lower()
            for line in words_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if lines:
            return tuple(lines)
    # Minimal emergency fallback if file is missing
    return tuple(sorted({w for words in ROW_SEED_WORDS.values() for w in words if w.isalpha()}))


ROW_SEED_WORDS: dict[int, list[str]] = {
    1: [
        "salad", "flask", "glass", "dad", "fall", "ask", "shall", "alaska",
        "flash", "halls", "glad", "half", "dash", "slash", "flag", "hash",
        "ash", "all", "add", "gas", "had", "has", "lad", "sad", "jag",
        "lag", "sag", "gal", "gash", "lash", "sash", "lass", "salads",
        "flasks", "falls", "alfalfa", "dallas",
    ],
    2: [
        "type", "write", "quite", "power", "tower", "water", "poetry", "quiet",
        "outer", "route", "report", "pretty", "party", "proper", "spirit",
        "true", "wire", "require", "priority", "quality", "upper", "quote",
        "trip", "your", "paper", "reply", "writer", "query", "equip", "tutor",
    ],
    3: [
        "zebra", "music", "civic", "magic", "cabin", "bronze", "frozen", "maximum",
        "example", "combine", "become", "common", "number", "public", "human",
        "custom", "blank", "climb", "exact", "quick", "check", "complex",
        "zero", "zone", "amazing", "balance", "branch", "canvas", "combat",
    ],
    4: [
        "10", "24", "365", "404", "1999", "2026", "50", "100", "45", "8080",
        "3.14", "24/7", "page12", "step3", "level9", "port80", "code42",
        "year2026", "item7", "room101", "v2.5", "top10", "day30",
    ],
    5: [
        "Hello!", "Wait?", "Yes,", "Check:", "Email:", "User@Home", "$19.99",
        "(50%)", "C++/Py", "Done!", "Stop;", "Look!", "Why?", "First:",
        "Great!", "Ready?", "Note:", "Save!", "Alpha & Beta",
    ],
    6: [
        "123", "456", "789", "1050", "3.14", "42.50", "10+25=35", "96/12=8",
        "15*4=60", "200-45=155", "8841", "7590", "0.25", "192.168", "4096",
        "512+256=768", "99.9", "1024",
    ],
    7: [
        "practice", "rhythm", "accuracy", "keyboard", "velocity", "morning",
        "horizon", "mountain", "balance", "journey", "building", "software",
        "focused", "comfort", "progress", "pattern", "message", "whisper",
        "lantern", "cascade", "velocity", "library",
    ],
}

QUOTES_CORPUS: list[str] = [
    "Simplicity is the soul of efficiency. Clean habits built slowly become effortless speed later.",
    "Precision comes before velocity. When every finger knows its home key, rhythm follows naturally.",
    "Do not watch your hands while typing; trust muscle memory and keep your eyes fixed ahead.",
    "Small daily sessions beat occasional marathons. Consistency turns awkward motions into flow.",
    "Good posture keeps shoulders relaxed, wrists neutral, and keystrokes crisp over long sessions.",
    "Measure what matters, focus on weak transitions, and celebrate steady improvement every week.",
]

STORIES_CORPUS: list[str] = [
    (
        "At dawn the old lighthouse keeper climbed the spiral stairs with a brass lantern in hand. "
        "Below, silver waves rolled steadily against the harbor wall while fishing boats prepared to sail. "
        "He checked the logbook, adjusted the lens, and watched the first gold light spread across the bay."
    ),
    (
        "Maya opened her notebook at the corner desk near the window. Rain tapped lightly on the glass "
        "as she sketched out the map for her autumn trip through northern valleys and quiet forest trails. "
        "Every mile promised fresh air, wooden bridges, and warm soup at small village inns."
    ),
    (
        "Inside the workshop, gears ticked with steady precision. Each spring and lever had been shaped by "
        "patient hands over many weeks. When the final pin slipped into place, the brass clock chimed "
        "clearly, marking noon across the sunlit courtyard."
    ),
]

CODE_SNIPPETS_CORPUS: list[str] = [
    (
        "def calculate_wpm(chars: int, seconds: float) -> float:\n"
        "    if chars <= 0 or seconds <= 0.0:\n"
        "        return 0.0\n"
        "    return (chars / 5.0) / (seconds / 60.0)"
    ),
    (
        "const filterWords = (words, allowed) => {\n"
        "  return words.filter((w) => [...w].every((ch) => allowed.has(ch)));\n"
        "};"
    ),
    (
        "SELECT profile_id, MAX(net_wpm) AS best_wpm, AVG(accuracy) AS avg_acc\n"
        "FROM test_results\n"
        "WHERE mode = 'speed_test'\n"
        "GROUP BY profile_id;"
    ),
    (
        "for idx, item in enumerate(items, start=1):\n"
        "    score = round(item['wpm'] * (item['accuracy'] / 100.0), 2)\n"
        "    print(f'#{idx}: {item[\"name\"]} -> {score}')"
    ),
]

NUMBERS_CORPUS: list[str] = [
    "104 289 371 450 592 618 734 805 912 1024 2048 3141 4096 5500 6789 7420 8813 9999",
    "12.50 48.75 99.95 105.00 250.25 365.24 512.80 740.15 899.99 1250.00 42.195 0.007",
    "192.168.1.1 255.255.255.0 8080 443 3000 5432 2026-12-17 09:45:30 24/7 100% 50/50",
]

PUNCTUATION_CORPUS: list[str] = [
    "Wait—did you say \"yes,\" or \"maybe\"? Check items #1, #2, and #3; then reply!",
    "Email: support@typemaster.local | Cost: $29.99 (20% off!) | Code: [A-Z0-9_]+",
    "\"Focus on accuracy,\" she noted; \"speed follows!\" Don't rush—keep your rhythm steady.",
]
