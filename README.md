# TypeMaster Pro

A 100% offline, modern desktop touch-typing tutor for Windows 10/11 built with Python, PySide6 (Qt), and SQLite.

## Features
- **Live Typing Engine**: Lag-free `QPainter` canvas built for 120+ WPM with instant green/red feedback, visible caret, Backspace or Stop-on-Error modes, and Shift/Caps Lock/Enter handling.
- **Row-Based Curriculum (7 Stages)**:
  1. Home Row (`A S D F G H J K L ;`)
  2. Top Row (`Q W E R T Y U I O P`)
  3. Bottom Row (`Z X C V B N M , . /`)
  4. Number Row (`1–0`)
  5. Shift & Punctuation Symbols
  6. Numeric Keypad (`0–9`, `+ - * / .`)
  7. Mixed Review (sentences & paragraphs)
  - Each row includes **A) Multi-Step Tutorial**, **B) Timed Row Test** (30s/1m/2m with stars, heatmap, and personal bests), and **C) Practice Words** filtered from 10,000+ common English words.
  - Includes a **1-Minute Placement Test** to skip ahead.
- **Adaptive Practice**: "Fix My Weak Keys" analyzes per-key errors, mistyped-for pairs, and slow bigrams to generate targeted drills.
- **Speed Tests & PDF Certificates**: 1, 3, 5, and 10-minute tests across Common Words, Quotes, Stories, Numbers, and Code Snippets with Gross vs Net WPM and exportable vector PDF certificates.
- **3 Typing Games + Gamification**: Word Rain, Ghost Race, Key Sniper, XP, levels, daily goals, streaks, and 10 unlockable badges.
- **Multi-Profile & Accessibility**: Separate local SQLite profiles, local leaderboard, Dark/Light themes, colorblind-safe palette, adjustable font size, dyslexia-friendly font option, 5 keyboard layouts (QWERTY, Dvorak, Colemak, AZERTY, QWERTZ), optional keystroke sounds, break reminders, resumable sessions, and JSON/CSV export & import.

## Project Structure
```text
main.py
build.py
requirements.txt
app/
  assets/       # Offline synthesized WAV sounds & icon generator
  core/         # Engine, metrics, curriculum, layouts, adaptive drills, PDF export, gamification
  data/         # SQLite persistence & bundled ~10,800-word English list
  ui/           # MainWindow, QSS themes, custom widgets (canvas, keyboard, charts), views
tests/          # Unit tests for metrics, engine, word filtering, and DB/gamification
```

## Run from Source
```powershell
pip install -r requirements.txt
python main.py
```

## Run Tests
```powershell
python -m pytest -v
# or
python -m unittest discover -s tests -v
```

## Build Single Windows `.exe`
```powershell
python build.py
```
The standalone executable is created at `dist\TypeMasterPro.exe`.
