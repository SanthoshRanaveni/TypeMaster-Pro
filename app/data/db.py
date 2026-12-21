"""SQLite persistence layer with schema migrations, profiles, stats, and settings."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import json
from pathlib import Path
import sqlite3
from typing import Any

from app.core.curriculum import get_stages
from app.core.engine import TypingEngine
from app.core.metrics import MetricsSnapshot


def get_user_data_dir() -> Path:
    """Return a writable per-user local data directory, with portable/temp fallbacks."""
    import os
    import sys
    import tempfile

    candidates: list[Path] = []
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        candidates.append(Path(local_app) / "TypeMasterPro")
    candidates.append(Path.home() / ".typemaster_pro")
    if not getattr(sys, "frozen", False):
        candidates.append(Path(__file__).resolve().parent.parent.parent / "user_data")
    candidates.append(Path(tempfile.gettempdir()) / "TypeMasterPro")

    for cand in candidates:
        try:
            cand.mkdir(parents=True, exist_ok=True)
            probe = cand / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return cand
        except OSError:
            continue
    return Path(tempfile.gettempdir())


def default_db_path() -> Path:
    """Return per-user writable local database path on Windows/desktop."""
    return get_user_data_dir() / "typemaster.db"


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    avatar TEXT NOT NULL DEFAULT '⌨️',
    xp INTEGER NOT NULL DEFAULT 0,
    level INTEGER NOT NULL DEFAULT 1,
    daily_goal_minutes INTEGER NOT NULL DEFAULT 15,
    streak_days INTEGER NOT NULL DEFAULT 0,
    last_practice_date TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lessons (
    lesson_id TEXT PRIMARY KEY,
    stage_id INTEGER NOT NULL,
    step_index INTEGER NOT NULL,
    title TEXT NOT NULL,
    min_wpm REAL NOT NULL,
    min_accuracy REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS lesson_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL,
    lesson_id TEXT NOT NULL,
    stage_id INTEGER NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0,
    stars INTEGER NOT NULL DEFAULT 0,
    best_wpm REAL NOT NULL DEFAULT 0.0,
    best_accuracy REAL NOT NULL DEFAULT 0.0,
    attempts INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    UNIQUE(profile_id, lesson_id),
    FOREIGN KEY(profile_id) REFERENCES profiles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS test_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL,
    mode TEXT NOT NULL,
    stage_id INTEGER NOT NULL DEFAULT 0,
    duration_seconds REAL NOT NULL DEFAULT 0.0,
    gross_wpm REAL NOT NULL DEFAULT 0.0,
    net_wpm REAL NOT NULL DEFAULT 0.0,
    cpm REAL NOT NULL DEFAULT 0.0,
    accuracy REAL NOT NULL DEFAULT 100.0,
    error_count INTEGER NOT NULL DEFAULT 0,
    consistency REAL NOT NULL DEFAULT 100.0,
    passed INTEGER NOT NULL DEFAULT 1,
    stars INTEGER NOT NULL DEFAULT 0,
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY(profile_id) REFERENCES profiles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS key_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL,
    key_char TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    errors INTEGER NOT NULL DEFAULT 0,
    total_latency_ms REAL NOT NULL DEFAULT 0.0,
    latency_samples INTEGER NOT NULL DEFAULT 0,
    mistyped_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE(profile_id, key_char),
    FOREIGN KEY(profile_id) REFERENCES profiles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS bigram_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL,
    bigram TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    errors INTEGER NOT NULL DEFAULT 0,
    total_latency_ms REAL NOT NULL DEFAULT 0.0,
    latency_samples INTEGER NOT NULL DEFAULT 0,
    UNIQUE(profile_id, bigram),
    FOREIGN KEY(profile_id) REFERENCES profiles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS achievements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL,
    badge_id TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    unlocked_at TEXT NOT NULL,
    UNIQUE(profile_id, badge_id),
    FOREIGN KEY(profile_id) REFERENCES profiles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS settings (
    profile_id INTEGER NOT NULL DEFAULT 0,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    PRIMARY KEY(profile_id, key)
);

CREATE TABLE IF NOT EXISTS custom_texts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(profile_id) REFERENCES profiles(id) ON DELETE CASCADE
);
"""


DEFAULT_SETTINGS: dict[str, Any] = {
    "theme": "dark",
    "colorblind": False,
    "layout_id": "qwerty",
    "allow_backspace": True,
    "stop_on_error": False,
    "font_size": 22,
    "dyslexia_font": False,
    "sound_enabled": True,
    "sound_volume": 65,
    "hide_virtual_keyboard": False,
    "break_reminder_minutes": 20,
    "onboarding_done": False,
}


class Database:
    """Local SQLite database manager for profiles, lessons, stats, and settings."""

    CURRENT_VERSION = 1

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self._init_schema()
        self._seed_lessons()

    def close(self) -> None:
        self.conn.close()

    def _init_schema(self) -> None:
        self.conn.executescript(SCHEMA_SQL)
        cur = self.conn.execute("SELECT MAX(version) AS v FROM schema_migrations")
        row = cur.fetchone()
        ver = row["v"] if row and row["v"] is not None else 0
        if ver < self.CURRENT_VERSION:
            self.conn.execute(
                "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                (self.CURRENT_VERSION, datetime.now().isoformat(timespec="seconds")),
            )
            self.conn.commit()

    def _seed_lessons(self) -> None:
        for stage in get_stages():
            for idx, step in enumerate(stage.steps):
                if step.is_intro:
                    continue
                self.conn.execute(
                    """
                    INSERT INTO lessons(lesson_id, stage_id, step_index, title, min_wpm, min_accuracy)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(lesson_id) DO UPDATE SET
                        stage_id=excluded.stage_id,
                        step_index=excluded.step_index,
                        title=excluded.title,
                        min_wpm=excluded.min_wpm,
                        min_accuracy=excluded.min_accuracy
                    """,
                    (step.step_id, stage.stage_id, idx, step.title, step.min_wpm, step.min_accuracy),
                )
        self.conn.commit()

    # ---------- PROFILES ----------
    def list_profiles(self) -> list[dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM profiles ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]

    def get_profile(self, profile_id: int) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM profiles WHERE id = ?", (profile_id,)).fetchone()
        return dict(row) if row else None

    def create_profile(
        self, name: str, avatar: str = "⌨️", daily_goal_minutes: int = 15
    ) -> dict[str, Any]:
        clean_name = name.strip() or "Typist"
        now = datetime.now().isoformat(timespec="seconds")
        # Ensure unique name if duplicate chosen
        existing = self.conn.execute(
            "SELECT id FROM profiles WHERE lower(name) = lower(?)", (clean_name,)
        ).fetchone()
        if existing:
            clean_name = f"{clean_name} ({datetime.now().strftime('%H%M%S')})"
        cur = self.conn.execute(
            """
            INSERT INTO profiles(name, avatar, daily_goal_minutes, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (clean_name, avatar, daily_goal_minutes, now),
        )
        self.conn.commit()
        return self.get_profile(int(cur.lastrowid))  # type: ignore[return-value]

    def update_profile(
        self,
        profile_id: int,
        name: str | None = None,
        avatar: str | None = None,
        daily_goal_minutes: int | None = None,
    ) -> None:
        prof = self.get_profile(profile_id)
        if not prof:
            return
        self.conn.execute(
            "UPDATE profiles SET name=?, avatar=?, daily_goal_minutes=? WHERE id=?",
            (
                name.strip() if name else prof["name"],
                avatar if avatar else prof["avatar"],
                daily_goal_minutes if daily_goal_minutes is not None else prof["daily_goal_minutes"],
                profile_id,
            ),
        )
        self.conn.commit()

    def delete_profile(self, profile_id: int) -> None:
        self.conn.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
        self.conn.execute("DELETE FROM settings WHERE profile_id = ?", (profile_id,))
        self.conn.commit()

    def ensure_default_profile(self) -> dict[str, Any]:
        profiles = self.list_profiles()
        if profiles:
            active_id = self.get_global_setting("active_profile_id")
            if active_id is not None:
                found = self.get_profile(int(active_id))
                if found:
                    return found
            return profiles[0]
        prof = self.create_profile("Default User", "⌨️", 15)
        self.set_global_setting("active_profile_id", prof["id"])
        return prof

    # ---------- SETTINGS ----------
    def get_global_setting(self, key: str, default: Any = None) -> Any:
        row = self.conn.execute(
            "SELECT value FROM settings WHERE profile_id = 0 AND key = ?", (key,)
        ).fetchone()
        if not row:
            return default
        return json.loads(row["value"])

    def set_global_setting(self, key: str, value: Any) -> None:
        self.conn.execute(
            """
            INSERT INTO settings(profile_id, key, value) VALUES (0, ?, ?)
            ON CONFLICT(profile_id, key) DO UPDATE SET value=excluded.value
            """,
            (key, json.dumps(value)),
        )
        self.conn.commit()

    def get_all_settings(self, profile_id: int = 0) -> dict[str, Any]:
        merged = dict(DEFAULT_SETTINGS)
        rows = self.conn.execute(
            "SELECT key, value FROM settings WHERE profile_id = ?", (profile_id,)
        ).fetchall()
        for r in rows:
            try:
                merged[r["key"]] = json.loads(r["value"])
            except Exception:
                pass
        return merged

    def save_setting(self, key: str, value: Any, profile_id: int = 0) -> None:
        self.conn.execute(
            """
            INSERT INTO settings(profile_id, key, value) VALUES (?, ?, ?)
            ON CONFLICT(profile_id, key) DO UPDATE SET value=excluded.value
            """,
            (profile_id, key, json.dumps(value)),
        )
        self.conn.commit()

    # ---------- SESSION & STATS RECORDING ----------
    def record_lesson_attempt(
        self,
        profile_id: int,
        stage_id: int,
        lesson_id: str,
        snapshot: MetricsSnapshot,
        passed: bool,
        stars: int,
    ) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        existing = self.conn.execute(
            "SELECT * FROM lesson_progress WHERE profile_id=? AND lesson_id=?",
            (profile_id, lesson_id),
        ).fetchone()
        if existing:
            completed = 1 if (existing["completed"] or passed) else 0
            best_stars = max(int(existing["stars"]), stars)
            best_wpm = max(float(existing["best_wpm"]), snapshot.net_wpm)
            best_acc = max(float(existing["best_accuracy"]), snapshot.accuracy)
            attempts = int(existing["attempts"]) + 1
            self.conn.execute(
                """
                UPDATE lesson_progress
                SET completed=?, stars=?, best_wpm=?, best_accuracy=?, attempts=?, updated_at=?
                WHERE id=?
                """,
                (completed, best_stars, best_wpm, best_acc, attempts, now, existing["id"]),
            )
        else:
            self.conn.execute(
                """
                INSERT INTO lesson_progress(
                    profile_id, lesson_id, stage_id, completed, stars, best_wpm, best_accuracy, attempts, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    profile_id,
                    lesson_id,
                    stage_id,
                    1 if passed else 0,
                    stars,
                    snapshot.net_wpm,
                    snapshot.accuracy,
                    now,
                ),
            )
        self.conn.commit()

    def record_test_result(
        self,
        profile_id: int,
        mode: str,
        stage_id: int,
        duration_seconds: float,
        snapshot: MetricsSnapshot,
        passed: bool = True,
        stars: int = 0,
        notes: str = "",
    ) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        cur = self.conn.execute(
            """
            INSERT INTO test_results(
                profile_id, mode, stage_id, duration_seconds, gross_wpm, net_wpm,
                cpm, accuracy, error_count, consistency, passed, stars, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                profile_id,
                mode,
                stage_id,
                duration_seconds,
                snapshot.gross_wpm,
                snapshot.net_wpm,
                snapshot.cpm,
                snapshot.accuracy,
                snapshot.error_count,
                snapshot.consistency,
                1 if passed else 0,
                stars,
                notes,
                now,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def record_engine_key_stats(self, profile_id: int, engine: TypingEngine) -> None:
        """Merge per-key and bigram stats from a completed TypingEngine into SQLite."""
        for key_char, acc in engine.key_stats.items():
            if not key_char or acc.attempts <= 0:
                continue
            row = self.conn.execute(
                "SELECT * FROM key_stats WHERE profile_id=? AND key_char=?",
                (profile_id, key_char),
            ).fetchone()
            if row:
                mistyped = json.loads(row["mistyped_json"] or "{}")
                for k, cnt in acc.mistyped_for.items():
                    mistyped[k] = int(mistyped.get(k, 0)) + cnt
                self.conn.execute(
                    """
                    UPDATE key_stats
                    SET attempts=?, errors=?, total_latency_ms=?, latency_samples=?, mistyped_json=?
                    WHERE id=?
                    """,
                    (
                        int(row["attempts"]) + acc.attempts,
                        int(row["errors"]) + acc.errors,
                        float(row["total_latency_ms"]) + acc.total_latency_ms,
                        int(row["latency_samples"]) + acc.latency_samples,
                        json.dumps(mistyped),
                        row["id"],
                    ),
                )
            else:
                self.conn.execute(
                    """
                    INSERT INTO key_stats(
                        profile_id, key_char, attempts, errors, total_latency_ms, latency_samples, mistyped_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        profile_id,
                        key_char,
                        acc.attempts,
                        acc.errors,
                        acc.total_latency_ms,
                        acc.latency_samples,
                        json.dumps(acc.mistyped_for),
                    ),
                )

        for bigram, b_acc in engine.bigram_stats.items():
            if not bigram or b_acc.attempts <= 0:
                continue
            row = self.conn.execute(
                "SELECT * FROM bigram_stats WHERE profile_id=? AND bigram=?",
                (profile_id, bigram),
            ).fetchone()
            if row:
                self.conn.execute(
                    """
                    UPDATE bigram_stats
                    SET attempts=?, errors=?, total_latency_ms=?, latency_samples=?
                    WHERE id=?
                    """,
                    (
                        int(row["attempts"]) + b_acc.attempts,
                        int(row["errors"]) + b_acc.errors,
                        float(row["total_latency_ms"]) + b_acc.total_latency_ms,
                        int(row["latency_samples"]) + b_acc.latency_samples,
                        row["id"],
                    ),
                )
            else:
                self.conn.execute(
                    """
                    INSERT INTO bigram_stats(
                        profile_id, bigram, attempts, errors, total_latency_ms, latency_samples
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        profile_id,
                        bigram,
                        b_acc.attempts,
                        b_acc.errors,
                        b_acc.total_latency_ms,
                        b_acc.latency_samples,
                    ),
                )
        self.conn.commit()

    def update_streak_and_xp(self, profile_id: int, xp_earned: int) -> tuple[int, int, int]:
        """Update profile XP, level, and daily streak; return (xp, level, streak_days)."""
        prof = self.get_profile(profile_id)
        if not prof:
            return 0, 1, 0
        today = date.today()
        today_str = today.isoformat()
        last_str = prof.get("last_practice_date") or ""
        streak = int(prof.get("streak_days") or 0)

        if last_str == today_str:
            streak = max(1, streak)
        elif last_str == (today - timedelta(days=1)).isoformat():
            streak += 1
        else:
            streak = 1

        new_xp = int(prof.get("xp") or 0) + max(0, xp_earned)
        new_level = max(1, 1 + int((new_xp / 100.0) ** 0.65))
        self.conn.execute(
            """
            UPDATE profiles SET xp=?, level=?, streak_days=?, last_practice_date=? WHERE id=?
            """,
            (new_xp, new_level, streak, today_str, profile_id),
        )
        self.conn.commit()
        return new_xp, new_level, streak

    # ---------- QUERIES FOR PROGRESS, CHARTS, HEATMAP, LEADERBOARD ----------
    def get_lesson_progress_map(self, profile_id: int) -> dict[str, dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM lesson_progress WHERE profile_id=?", (profile_id,)
        ).fetchall()
        return {r["lesson_id"]: dict(r) for r in rows}

    def get_row_personal_bests(self, profile_id: int) -> dict[int, float]:
        rows = self.conn.execute(
            """
            SELECT stage_id, MAX(net_wpm) AS best_wpm
            FROM test_results
            WHERE profile_id=? AND mode='row_test' AND duration_seconds >= 2.0
            GROUP BY stage_id
            """,
            (profile_id,),
        ).fetchall()
        return {int(r["stage_id"]): float(r["best_wpm"]) for r in rows if r["best_wpm"] is not None}

    def get_test_history(
        self, profile_id: int, limit: int = 40, mode: str | None = None
    ) -> list[dict[str, Any]]:
        if mode:
            rows = self.conn.execute(
                """
                SELECT * FROM test_results
                WHERE profile_id=? AND mode=?
                ORDER BY id DESC LIMIT ?
                """,
                (profile_id, mode, limit),
            ).fetchall()
        else:
            rows = self.conn.execute(
                """
                SELECT * FROM test_results
                WHERE profile_id=?
                ORDER BY id DESC LIMIT ?
                """,
                (profile_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_profile_summary(self, profile_id: int) -> dict[str, Any]:
        prof = self.get_profile(profile_id) or {}
        agg = self.conn.execute(
            """
            SELECT
                COUNT(*) AS session_count,
                COALESCE(MAX(net_wpm), 0.0) AS best_wpm,
                COALESCE(AVG(net_wpm), 0.0) AS avg_wpm,
                COALESCE(AVG(accuracy), 100.0) AS avg_accuracy,
                COALESCE(SUM(duration_seconds), 0.0) AS total_seconds
            FROM test_results
            WHERE profile_id=?
            """,
            (profile_id,),
        ).fetchone()
        lessons_done = self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM lesson_progress WHERE profile_id=? AND completed=1",
            (profile_id,),
        ).fetchone()
        today_prefix = date.today().isoformat()
        today_secs_row = self.conn.execute(
            """
            SELECT COALESCE(SUM(duration_seconds), 0.0) AS sec
            FROM test_results
            WHERE profile_id=? AND created_at LIKE ?
            """,
            (profile_id, f"{today_prefix}%"),
        ).fetchone()

        return {
            "profile": prof,
            "session_count": int(agg["session_count"]) if agg else 0,
            "best_wpm": float(agg["best_wpm"]) if agg else 0.0,
            "avg_wpm": float(agg["avg_wpm"]) if agg else 0.0,
            "avg_accuracy": float(agg["avg_accuracy"]) if agg else 100.0,
            "total_seconds": float(agg["total_seconds"]) if agg else 0.0,
            "today_seconds": float(today_secs_row["sec"]) if today_secs_row else 0.0,
            "lessons_completed": int(lessons_done["cnt"]) if lessons_done else 0,
        }

    def get_key_stats_list(self, profile_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM key_stats WHERE profile_id=? ORDER BY attempts DESC",
            (profile_id,),
        ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            attempts = int(r["attempts"])
            errors = int(r["errors"])
            samples = int(r["latency_samples"])
            acc = ((attempts - errors) / attempts) * 100.0 if attempts > 0 else 100.0
            avg_lat = (float(r["total_latency_ms"]) / samples) if samples > 0 else 0.0
            mistyped = json.loads(r["mistyped_json"] or "{}")
            top_mistyped = sorted(mistyped.items(), key=lambda kv: kv[1], reverse=True)[:2]
            out.append({
                "key_char": r["key_char"],
                "attempts": attempts,
                "errors": errors,
                "accuracy": acc,
                "avg_latency_ms": avg_lat,
                "mistyped": top_mistyped,
            })
        return out

    def get_key_accuracy_heatmap(self, profile_id: int) -> dict[str, float]:
        stats = self.get_key_stats_list(profile_id)
        return {item["key_char"]: item["accuracy"] for item in stats if item["attempts"] >= 1}

    def get_slowest_bigrams(self, profile_id: int, limit: int = 12) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT *,
                   CASE WHEN latency_samples > 0 THEN total_latency_ms / latency_samples ELSE 0 END AS avg_lat
            FROM bigram_stats
            WHERE profile_id=? AND attempts >= 2
            ORDER BY avg_lat DESC, errors DESC
            LIMIT ?
            """,
            (profile_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_leaderboard(self) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT
                p.id, p.name, p.avatar, p.level, p.xp, p.streak_days,
                COALESCE(MAX(t.net_wpm), 0.0) AS best_wpm,
                COALESCE(AVG(t.accuracy), 0.0) AS avg_acc,
                COUNT(t.id) AS sessions
            FROM profiles p
            LEFT JOIN test_results t ON t.profile_id = p.id
            GROUP BY p.id
            ORDER BY best_wpm DESC, p.xp DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]

    # ---------- ACHIEVEMENTS ----------
    def list_achievements(self, profile_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM achievements WHERE profile_id=? ORDER BY unlocked_at DESC",
            (profile_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def unlock_achievement(
        self, profile_id: int, badge_id: str, title: str, description: str
    ) -> bool:
        now = datetime.now().isoformat(timespec="seconds")
        cur = self.conn.execute(
            """
            INSERT OR IGNORE INTO achievements(profile_id, badge_id, title, description, unlocked_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (profile_id, badge_id, title, description, now),
        )
        self.conn.commit()
        return cur.rowcount > 0

    # ---------- CUSTOM TEXTS ----------
    def list_custom_texts(self, profile_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM custom_texts WHERE profile_id=? ORDER BY id DESC",
            (profile_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def save_custom_text(self, profile_id: int, title: str, content: str) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        cur = self.conn.execute(
            "INSERT INTO custom_texts(profile_id, title, content, created_at) VALUES (?, ?, ?, ?)",
            (profile_id, title, content, now),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    # ---------- EXPORT / IMPORT ----------
    def export_profile_json(self, profile_id: int) -> dict[str, Any]:
        return {
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "profile": self.get_profile(profile_id),
            "lesson_progress": list(self.get_lesson_progress_map(profile_id).values()),
            "test_results": self.get_test_history(profile_id, limit=1000),
            "key_stats": [
                dict(r)
                for r in self.conn.execute(
                    "SELECT * FROM key_stats WHERE profile_id=?", (profile_id,)
                ).fetchall()
            ],
            "bigram_stats": [
                dict(r)
                for r in self.conn.execute(
                    "SELECT * FROM bigram_stats WHERE profile_id=?", (profile_id,)
                ).fetchall()
            ],
            "achievements": self.list_achievements(profile_id),
            "custom_texts": self.list_custom_texts(profile_id),
        }

    def import_profile_json(self, payload: dict[str, Any]) -> int:
        """Import an exported profile JSON as a new or merged profile and return its ID."""
        p_data = payload.get("profile") or {}
        prof = self.create_profile(
            name=str(p_data.get("name", "Imported User")),
            avatar=str(p_data.get("avatar", "⌨️")),
            daily_goal_minutes=int(p_data.get("daily_goal_minutes", 15)),
        )
        pid = int(prof["id"])
        self.conn.execute(
            "UPDATE profiles SET xp=?, level=?, streak_days=?, last_practice_date=? WHERE id=?",
            (
                int(p_data.get("xp", 0)),
                int(p_data.get("level", 1)),
                int(p_data.get("streak_days", 0)),
                str(p_data.get("last_practice_date", "")),
                pid,
            ),
        )
        for lp in payload.get("lesson_progress", []):
            self.conn.execute(
                """
                INSERT OR IGNORE INTO lesson_progress(
                    profile_id, lesson_id, stage_id, completed, stars, best_wpm, best_accuracy, attempts, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    lp.get("lesson_id", ""),
                    int(lp.get("stage_id", 1)),
                    int(lp.get("completed", 0)),
                    int(lp.get("stars", 0)),
                    float(lp.get("best_wpm", 0.0)),
                    float(lp.get("best_accuracy", 0.0)),
                    int(lp.get("attempts", 1)),
                    str(lp.get("updated_at", datetime.now().isoformat(timespec="seconds"))),
                ),
            )
        for tr in payload.get("test_results", []):
            self.conn.execute(
                """
                INSERT INTO test_results(
                    profile_id, mode, stage_id, duration_seconds, gross_wpm, net_wpm,
                    cpm, accuracy, error_count, consistency, passed, stars, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    str(tr.get("mode", "practice")),
                    int(tr.get("stage_id", 0)),
                    float(tr.get("duration_seconds", 0.0)),
                    float(tr.get("gross_wpm", 0.0)),
                    float(tr.get("net_wpm", 0.0)),
                    float(tr.get("cpm", 0.0)),
                    float(tr.get("accuracy", 100.0)),
                    int(tr.get("error_count", 0)),
                    float(tr.get("consistency", 100.0)),
                    int(tr.get("passed", 1)),
                    int(tr.get("stars", 0)),
                    str(tr.get("notes", "")),
                    str(tr.get("created_at", datetime.now().isoformat(timespec="seconds"))),
                ),
            )
        for ks in payload.get("key_stats", []):
            self.conn.execute(
                """
                INSERT OR IGNORE INTO key_stats(
                    profile_id, key_char, attempts, errors, total_latency_ms, latency_samples, mistyped_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    str(ks.get("key_char", "")),
                    int(ks.get("attempts", 0)),
                    int(ks.get("errors", 0)),
                    float(ks.get("total_latency_ms", 0.0)),
                    int(ks.get("latency_samples", 0)),
                    str(ks.get("mistyped_json", "{}")),
                ),
            )
        for bs in payload.get("bigram_stats", []):
            self.conn.execute(
                """
                INSERT OR IGNORE INTO bigram_stats(
                    profile_id, bigram, attempts, errors, total_latency_ms, latency_samples
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    str(bs.get("bigram", "")),
                    int(bs.get("attempts", 0)),
                    int(bs.get("errors", 0)),
                    float(bs.get("total_latency_ms", 0.0)),
                    int(bs.get("latency_samples", 0)),
                ),
            )
        for ach in payload.get("achievements", []):
            self.conn.execute(
                """
                INSERT OR IGNORE INTO achievements(profile_id, badge_id, title, description, unlocked_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    str(ach.get("badge_id", "")),
                    str(ach.get("title", "")),
                    str(ach.get("description", "")),
                    str(ach.get("unlocked_at", datetime.now().isoformat(timespec="seconds"))),
                ),
            )
        for ct in payload.get("custom_texts", []):
            self.conn.execute(
                "INSERT INTO custom_texts(profile_id, title, content, created_at) VALUES (?, ?, ?, ?)",
                (
                    pid,
                    str(ct.get("title", "Imported Lesson")),
                    str(ct.get("content", "")),
                    str(ct.get("created_at", datetime.now().isoformat(timespec="seconds"))),
                ),
            )
        self.conn.commit()
        return pid
