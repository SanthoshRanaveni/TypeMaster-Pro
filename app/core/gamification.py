"""Gamification system: XP thresholds, level progress, and achievement badges."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.metrics import MetricsSnapshot
from app.data.db import Database


@dataclass(frozen=True)
class BadgeDef:
    badge_id: str
    title: str
    description: str
    icon: str


BADGE_CATALOG: tuple[BadgeDef, ...] = (
    BadgeDef("first_session", "First Steps", "Complete your first lesson, test, or drill.", "🌱"),
    BadgeDef("speed_40", "First 40 WPM", "Reach 40+ Net WPM in a session.", "⚡"),
    BadgeDef("speed_60", "Velocity 60", "Reach 60+ Net WPM in a session.", "🚀"),
    BadgeDef("speed_80", "Keyboard Virtuoso", "Reach 80+ Net WPM in a session.", "👑"),
    BadgeDef("perfect_acc", "100% Accuracy", "Finish a session with 100.0% accuracy.", "🎯"),
    BadgeDef("streak_3", "3-Day Streak", "Practice 3 days in a row.", "🔥"),
    BadgeDef("streak_7", "7-Day Streak", "Practice 7 consecutive days.", "🏆"),
    BadgeDef("lessons_5", "Row Apprentice", "Complete 5 curriculum lessons.", "📘"),
    BadgeDef("lessons_15", "Touch Typing Pro", "Complete 15 curriculum lessons.", "🎓"),
    BadgeDef("gamer", "Arcade Challenger", "Score 200+ points in any typing game.", "🎮"),
)


def xp_for_level(level: int) -> int:
    """Cumulative XP required to reach a given level."""
    if level <= 1:
        return 0
    return int(((level - 1) ** (1.0 / 0.65)) * 100.0)


def evaluate_badges(
    db: Database,
    profile_id: int,
    snapshot: MetricsSnapshot | None = None,
    game_score: int = 0,
) -> list[BadgeDef]:
    """Check and unlock any newly earned badges for profile_id; return newly unlocked list."""
    summary = db.get_profile_summary(profile_id)
    prof = summary["profile"]
    streak = int(prof.get("streak_days", 0))
    lessons_done = int(summary["lessons_completed"])
    sessions = int(summary["session_count"])
    best_wpm = float(summary["best_wpm"])

    newly_unlocked: list[BadgeDef] = []

    def try_unlock(badge: BadgeDef) -> None:
        if db.unlock_achievement(profile_id, badge.badge_id, badge.title, badge.description):
            newly_unlocked.append(badge)

    by_id = {b.badge_id: b for b in BADGE_CATALOG}

    if sessions >= 1:
        try_unlock(by_id["first_session"])
    wpm = max(best_wpm, snapshot.net_wpm if snapshot else 0.0)
    if wpm >= 40.0:
        try_unlock(by_id["speed_40"])
    if wpm >= 60.0:
        try_unlock(by_id["speed_60"])
    if wpm >= 80.0:
        try_unlock(by_id["speed_80"])
    if snapshot is not None and snapshot.total_keystrokes >= 10 and snapshot.accuracy >= 99.99:
        try_unlock(by_id["perfect_acc"])
    if streak >= 3:
        try_unlock(by_id["streak_3"])
    if streak >= 7:
        try_unlock(by_id["streak_7"])
    if lessons_done >= 5:
        try_unlock(by_id["lessons_5"])
    if lessons_done >= 15:
        try_unlock(by_id["lessons_15"])
    if game_score >= 200:
        try_unlock(by_id["gamer"])

    return newly_unlocked
