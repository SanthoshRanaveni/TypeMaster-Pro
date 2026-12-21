"""Keyboard layout definitions (QWERTY, Dvorak, Colemak, AZERTY, QWERTZ) and finger zones."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Finger(str, Enum):
    """Eight finger zones plus thumbs."""

    L_PINKY = "L_PINKY"
    L_RING = "L_RING"
    L_MIDDLE = "L_MIDDLE"
    L_INDEX = "L_INDEX"
    THUMB = "THUMB"
    R_INDEX = "R_INDEX"
    R_MIDDLE = "R_MIDDLE"
    R_RING = "R_RING"
    R_PINKY = "R_PINKY"


FINGER_LABELS: dict[Finger, str] = {
    Finger.L_PINKY: "Left Pinky",
    Finger.L_RING: "Left Ring",
    Finger.L_MIDDLE: "Left Middle",
    Finger.L_INDEX: "Left Index",
    Finger.THUMB: "Thumb",
    Finger.R_INDEX: "Right Index",
    Finger.R_MIDDLE: "Right Middle",
    Finger.R_RING: "Right Ring",
    Finger.R_PINKY: "Right Pinky",
}

FINGER_COLORS_DARK: dict[Finger, str] = {
    Finger.L_PINKY: "#C06C84",
    Finger.L_RING: "#D48C46",
    Finger.L_MIDDLE: "#5B9A6E",
    Finger.L_INDEX: "#4A8FE7",
    Finger.THUMB: "#6B7280",
    Finger.R_INDEX: "#38BDF8",
    Finger.R_MIDDLE: "#6EE7B7",
    Finger.R_RING: "#FBBF24",
    Finger.R_PINKY: "#F472B6",
}

FINGER_COLORS_LIGHT: dict[Finger, str] = {
    Finger.L_PINKY: "#FBCFE8",
    Finger.L_RING: "#FED7AA",
    Finger.L_MIDDLE: "#BBF7D0",
    Finger.L_INDEX: "#BFDBFE",
    Finger.THUMB: "#E2E8F0",
    Finger.R_INDEX: "#BAE6FD",
    Finger.R_MIDDLE: "#A7F3D0",
    Finger.R_RING: "#FEF08A",
    Finger.R_PINKY: "#F5D0FE",
}


@dataclass(frozen=True)
class KeySpec:
    """Physical key definition on the virtual keyboard."""

    key_id: str
    row: int
    label: str
    base: str
    shift: str
    finger: Finger
    width: float = 1.0
    is_modifier: bool = False


@dataclass(frozen=True)
class KeyboardLayout:
    """Full keyboard layout with main rows and numpad."""

    layout_id: str
    name: str
    rows: tuple[tuple[KeySpec, ...], ...]
    numpad_rows: tuple[tuple[KeySpec, ...], ...]
    home_keys: tuple[str, ...]
    top_keys: tuple[str, ...]
    bottom_keys: tuple[str, ...]
    number_keys: tuple[str, ...]


# Standard row finger assignments for main ANSI 14.5u-wide rows.
_NUM_FINGERS = (
    Finger.L_PINKY,
    Finger.L_PINKY,
    Finger.L_RING,
    Finger.L_MIDDLE,
    Finger.L_INDEX,
    Finger.L_INDEX,
    Finger.R_INDEX,
    Finger.R_INDEX,
    Finger.R_MIDDLE,
    Finger.R_RING,
    Finger.R_PINKY,
    Finger.R_PINKY,
    Finger.R_PINKY,
)
_ALPHA_FINGERS_10 = (
    Finger.L_PINKY,
    Finger.L_RING,
    Finger.L_MIDDLE,
    Finger.L_INDEX,
    Finger.L_INDEX,
    Finger.R_INDEX,
    Finger.R_INDEX,
    Finger.R_MIDDLE,
    Finger.R_RING,
    Finger.R_PINKY,
)


def _make_numpad() -> tuple[tuple[KeySpec, ...], ...]:
    return (
        (
            KeySpec("np_num", 0, "Num", "", "", Finger.R_INDEX, 1.0, True),
            KeySpec("np_div", 0, "/", "/", "/", Finger.R_MIDDLE, 1.0),
            KeySpec("np_mul", 0, "*", "*", "*", Finger.R_RING, 1.0),
            KeySpec("np_sub", 0, "-", "-", "-", Finger.R_PINKY, 1.0),
        ),
        (
            KeySpec("np_7", 1, "7", "7", "7", Finger.R_INDEX, 1.0),
            KeySpec("np_8", 1, "8", "8", "8", Finger.R_MIDDLE, 1.0),
            KeySpec("np_9", 1, "9", "9", "9", Finger.R_RING, 1.0),
            KeySpec("np_add", 1, "+", "+", "+", Finger.R_PINKY, 1.0),
        ),
        (
            KeySpec("np_4", 2, "4", "4", "4", Finger.R_INDEX, 1.0),
            KeySpec("np_5", 2, "5", "5", "5", Finger.R_MIDDLE, 1.0),
            KeySpec("np_6", 2, "6", "6", "6", Finger.R_RING, 1.0),
            KeySpec("np_eq", 2, "=", "=", "=", Finger.R_PINKY, 1.0),
        ),
        (
            KeySpec("np_1", 3, "1", "1", "1", Finger.R_INDEX, 1.0),
            KeySpec("np_2", 3, "2", "2", "2", Finger.R_MIDDLE, 1.0),
            KeySpec("np_3", 3, "3", "3", "3", Finger.R_RING, 1.0),
            KeySpec("np_ent", 3, "Ent", "\n", "\n", Finger.R_PINKY, 1.0, True),
        ),
        (
            KeySpec("np_0", 4, "0", "0", "0", Finger.THUMB, 2.0),
            KeySpec("np_dot", 4, ".", ".", ".", Finger.R_RING, 1.0),
            KeySpec("np_ent2", 4, "↵", "\n", "\n", Finger.R_PINKY, 1.0, True),
        ),
    )


def _build_layout(
    layout_id: str,
    name: str,
    num_pairs: list[tuple[str, str]],
    top_pairs: list[tuple[str, str]],
    home_pairs: list[tuple[str, str]],
    bottom_pairs: list[tuple[str, str]],
) -> KeyboardLayout:
    # Row 0: Backtick + 1..0 + - + = + Backspace (total 15u)
    row0: list[KeySpec] = []
    for idx, (base, sh) in enumerate(num_pairs):
        lbl = f"{sh}\n{base}" if sh and sh != base.upper() else base.upper()
        row0.append(KeySpec(f"r0_{idx}", 0, lbl, base, sh, _NUM_FINGERS[idx], 1.0))
    row0.append(KeySpec("backspace", 0, "Bksp", "", "", Finger.R_PINKY, 2.0, True))

    # Row 1: Tab (1.5u) + 12 keys + \ (1.5u) = 15u
    row1: list[KeySpec] = [KeySpec("tab", 1, "Tab", "\t", "\t", Finger.L_PINKY, 1.5, True)]
    for idx, (base, sh) in enumerate(top_pairs):
        finger = _ALPHA_FINGERS_10[idx] if idx < 10 else Finger.R_PINKY
        width = 1.5 if idx == 12 else 1.0
        lbl = base.upper() if base.isalpha() else base
        row1.append(KeySpec(f"r1_{idx}", 1, lbl, base, sh, finger, width))

    # Row 2: Caps (1.75u) + 11 keys + Enter (2.25u) = 15u
    row2: list[KeySpec] = [KeySpec("caps", 2, "Caps", "", "", Finger.L_PINKY, 1.75, True)]
    for idx, (base, sh) in enumerate(home_pairs):
        finger = _ALPHA_FINGERS_10[idx] if idx < 10 else Finger.R_PINKY
        lbl = base.upper() if base.isalpha() else base
        row2.append(KeySpec(f"r2_{idx}", 2, lbl, base, sh, finger, 1.0))
    row2.append(KeySpec("enter", 2, "Enter", "\n", "\n", Finger.R_PINKY, 2.25, True))

    # Row 3: LShift (2.25u) + 10 keys + RShift (2.75u) = 15u
    row3: list[KeySpec] = [KeySpec("lshift", 3, "Shift", "", "", Finger.L_PINKY, 2.25, True)]
    for idx, (base, sh) in enumerate(bottom_pairs):
        finger = _ALPHA_FINGERS_10[idx]
        lbl = base.upper() if base.isalpha() else base
        row3.append(KeySpec(f"r3_{idx}", 3, lbl, base, sh, finger, 1.0))
    row3.append(KeySpec("rshift", 3, "Shift", "", "", Finger.R_PINKY, 2.75, True))

    # Row 4: Bottom modifiers + Spacebar (total 15u)
    row4: list[KeySpec] = [
        KeySpec("lctrl", 4, "Ctrl", "", "", Finger.L_PINKY, 1.5, True),
        KeySpec("lalt", 4, "Alt", "", "", Finger.L_PINKY, 1.5, True),
        KeySpec("space", 4, "Space", " ", " ", Finger.THUMB, 9.0, False),
        KeySpec("ralt", 4, "Alt", "", "", Finger.R_PINKY, 1.5, True),
        KeySpec("rctrl", 4, "Ctrl", "", "", Finger.R_PINKY, 1.5, True),
    ]

    home_keys = tuple(b for b, _ in home_pairs[:10])
    top_keys = tuple(b for b, _ in top_pairs[:10])
    bottom_keys = tuple(b for b, _ in bottom_pairs[:10])
    number_keys = tuple(b for b, _ in num_pairs[1:11])

    return KeyboardLayout(
        layout_id=layout_id,
        name=name,
        rows=(tuple(row0), tuple(row1), tuple(row2), tuple(row3), tuple(row4)),
        numpad_rows=_make_numpad(),
        home_keys=home_keys,
        top_keys=top_keys,
        bottom_keys=bottom_keys,
        number_keys=number_keys,
    )


_QWERTY_NUM = [
    ("`", "~"), ("1", "!"), ("2", "@"), ("3", "#"), ("4", "$"),
    ("5", "%"), ("6", "^"), ("7", "&"), ("8", "*"), ("9", "("),
    ("0", ")"), ("-", "_"), ("=", "+"),
]

LAYOUTS: dict[str, KeyboardLayout] = {
    "qwerty": _build_layout(
        "qwerty",
        "QWERTY (US)",
        _QWERTY_NUM,
        [("q", "Q"), ("w", "W"), ("e", "E"), ("r", "R"), ("t", "T"), ("y", "Y"), ("u", "U"), ("i", "I"), ("o", "O"), ("p", "P"), ("[", "{"), ("]", "}"), ("\\", "|")],
        [("a", "A"), ("s", "S"), ("d", "D"), ("f", "F"), ("g", "G"), ("h", "H"), ("j", "J"), ("k", "K"), ("l", "L"), (";", ":"), ("'", '"')],
        [("z", "Z"), ("x", "X"), ("c", "C"), ("v", "V"), ("b", "B"), ("n", "N"), ("m", "M"), (",", "<"), (".", ">"), ("/", "?")],
    ),
    "dvorak": _build_layout(
        "dvorak",
        "Dvorak",
        [("`", "~"), ("1", "!"), ("2", "@"), ("3", "#"), ("4", "$"), ("5", "%"), ("6", "^"), ("7", "&"), ("8", "*"), ("9", "("), ("0", ")"), ("[", "{"), ("]", "}")],
        [("'", '"'), (",", "<"), (".", ">"), ("p", "P"), ("y", "Y"), ("f", "F"), ("g", "G"), ("c", "C"), ("r", "R"), ("l", "L"), ("/", "?"), ("=", "+"), ("\\", "|")],
        [("a", "A"), ("o", "O"), ("e", "E"), ("u", "U"), ("i", "I"), ("d", "D"), ("h", "H"), ("t", "T"), ("n", "N"), ("s", "S"), ("-", "_")],
        [(";", ":"), ("q", "Q"), ("j", "J"), ("k", "K"), ("x", "X"), ("b", "B"), ("m", "M"), ("w", "W"), ("v", "V"), ("z", "Z")],
    ),
    "colemak": _build_layout(
        "colemak",
        "Colemak",
        _QWERTY_NUM,
        [("q", "Q"), ("w", "W"), ("f", "F"), ("p", "P"), ("g", "G"), ("j", "J"), ("l", "L"), ("u", "U"), ("y", "Y"), (";", ":"), ("[", "{"), ("]", "}"), ("\\", "|")],
        [("a", "A"), ("r", "R"), ("s", "S"), ("t", "T"), ("d", "D"), ("h", "H"), ("n", "N"), ("e", "E"), ("i", "I"), ("o", "O"), ("'", '"')],
        [("z", "Z"), ("x", "X"), ("c", "C"), ("v", "V"), ("b", "B"), ("k", "K"), ("m", "M"), (",", "<"), (".", ">"), ("/", "?")],
    ),
    "azerty": _build_layout(
        "azerty",
        "AZERTY",
        [("²", "~"), ("&", "1"), ("é", "2"), ('"', "3"), ("'", "4"), ("(", "5"), ("-", "6"), ("è", "7"), ("_", "8"), ("ç", "9"), ("à", "0"), (")", "°"), ("=", "+")],
        [("a", "A"), ("z", "Z"), ("e", "E"), ("r", "R"), ("t", "T"), ("y", "Y"), ("u", "U"), ("i", "I"), ("o", "O"), ("p", "P"), ("^", "¨"), ("$", "£"), ("*", "µ")],
        [("q", "Q"), ("s", "S"), ("d", "D"), ("f", "F"), ("g", "G"), ("h", "H"), ("j", "J"), ("k", "K"), ("l", "L"), ("m", "M"), ("ù", "%")],
        [("w", "W"), ("x", "X"), ("c", "C"), ("v", "V"), ("b", "B"), ("n", "N"), (",", "?"), (";", "."), (":", "/"), ("!", "§")],
    ),
    "qwertz": _build_layout(
        "qwertz",
        "QWERTZ",
        [("^", "°"), ("1", "!"), ("2", '"'), ("3", "§"), ("4", "$"), ("5", "%"), ("6", "&"), ("7", "/"), ("8", "("), ("9", ")"), ("0", "="), ("ß", "?"), ("´", "`")],
        [("q", "Q"), ("w", "W"), ("e", "E"), ("r", "R"), ("t", "T"), ("z", "Z"), ("u", "U"), ("i", "I"), ("o", "O"), ("p", "P"), ("ü", "Ü"), ("+", "*"), ("#", "'")],
        [("a", "A"), ("s", "S"), ("d", "D"), ("f", "F"), ("g", "G"), ("h", "H"), ("j", "J"), ("k", "K"), ("l", "L"), ("ö", "Ö"), ("ä", "Ä")],
        [("y", "Y"), ("x", "X"), ("c", "C"), ("v", "V"), ("b", "B"), ("n", "N"), ("m", "M"), (",", ";"), (".", ":"), ("-", "_")],
    ),
}


def get_layout(layout_id: str) -> KeyboardLayout:
    """Return requested layout or QWERTY fallback."""
    return LAYOUTS.get(layout_id.lower(), LAYOUTS["qwerty"])


def find_key_for_char(
    layout: KeyboardLayout, char: str, prefer_numpad: bool = False
) -> tuple[KeySpec | None, KeySpec | None]:
    """Find (primary_key, shift_modifier_key_or_none) for a target character."""
    if not char:
        return None, None

    if prefer_numpad:
        for row in layout.numpad_rows:
            for key in row:
                if key.base == char or key.shift == char:
                    return key, None

    # Search main rows first for unshifted match, then shifted match
    for row in layout.rows:
        for key in row:
            if key.base == char:
                return key, None

    for row in layout.rows:
        for key in row:
            if key.shift == char and key.shift != key.base:
                # Choose opposite-hand Shift modifier
                is_left = key.finger in (
                    Finger.L_PINKY,
                    Finger.L_RING,
                    Finger.L_MIDDLE,
                    Finger.L_INDEX,
                )
                shift_id = "rshift" if is_left else "lshift"
                shift_key = next((k for k in layout.rows[3] if k.key_id == shift_id), None)
                return key, shift_key

    return None, None
