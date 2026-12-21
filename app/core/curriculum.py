"""Row-based curriculum definitions, drills, row tests, and friendly feedback."""

from __future__ import annotations

from dataclasses import dataclass
import random

from app.core.engine import TypingEngine
from app.core.metrics import MetricsSnapshot, calculate_stars
from app.core.word_filter import get_stage_word_pool


@dataclass(frozen=True)
class TutorialStep:
    """Single step inside a stage's tutorial."""

    step_id: str
    title: str
    new_keys: tuple[str, ...]
    instruction: str
    drill_text: str
    min_wpm: float
    min_accuracy: float
    is_intro: bool = False


@dataclass(frozen=True)
class CurriculumStage:
    """A full curriculum row/stage with intro, steps, and row test thresholds."""

    stage_id: int
    name: str
    subtitle: str
    intro_title: str
    intro_body: str
    posture_tips: tuple[str, ...]
    finger_guide: tuple[str, ...]
    min_wpm: float
    min_accuracy: float
    prefer_numpad: bool
    steps: tuple[TutorialStep, ...]


def _build_home_row_stage() -> CurriculumStage:
    return CurriculumStage(
        stage_id=1,
        name="Home Row",
        subtitle="A S D F  G H  J K L ;",
        intro_title="Welcome to the Home Row",
        intro_body=(
            "Touch typing begins on the Home Row. Your eight fingers rest gently on "
            "A S D F (left hand) and J K L ; (right hand), while your thumbs hover over "
            "the Spacebar. Feel the small tactile ridges on F and J so your hands always "
            "find home without looking down."
        ),
        posture_tips=(
            "Sit upright with feet flat on the floor and elbows bent near 90°.",
            "Keep wrists floating neutrally — avoid resting them heavily on the desk edge.",
            "Curve your fingers gently and press keys with light, crisp taps.",
            "Keep your eyes on the screen, never on the physical keyboard.",
        ),
        finger_guide=(
            "Left Pinky → A   |   Left Ring → S   |   Left Middle → D   |   Left Index → F & G",
            "Right Index → J & H   |   Right Middle → K   |   Right Ring → L   |   Right Pinky → ;",
            "Thumbs → Spacebar",
        ),
        min_wpm=12.0,
        min_accuracy=90.0,
        prefer_numpad=False,
        steps=(
            TutorialStep(
                step_id="s1_intro",
                title="Posture & Finger Map",
                new_keys=(),
                instruction="Review finger placement and posture, then click 'Start Step 1' when ready.",
                drill_text="",
                min_wpm=0.0,
                min_accuracy=0.0,
                is_intro=True,
            ),
            TutorialStep(
                step_id="s1_fj",
                title="Index Fingers: F & J",
                new_keys=("f", "j"),
                instruction="Place left index on F and right index on J. Feel the bumps and tap smoothly.",
                drill_text="ff jj fj jf ffj jjf fjj jff fjf jfj fj jf ff jj fjjf jffj",
                min_wpm=10.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s1_dk",
                title="Middle Fingers: D & K",
                new_keys=("d", "k"),
                instruction="Introduce D (left middle) and K (right middle), keeping F and J anchored.",
                drill_text="dd kk dk kd ddk kkd fjdk dfjk kdfj jfkd fd jk dkf jkd fjdk",
                min_wpm=11.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s1_sl",
                title="Ring Fingers: S & L",
                new_keys=("s", "l"),
                instruction="Add S (left ring) and L (right ring) for steady 3-finger flow on each hand.",
                drill_text="ss ll sl ls fds jkl sldk klds sf jl dsl kls fds jkl sldk",
                min_wpm=12.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s1_asemi",
                title="Pinky Fingers: A & ;",
                new_keys=("a", ";"),
                instruction="Reach lightly with your left pinky for A and right pinky for semicolon (;).",
                drill_text="aa ;; a; ;a asdf jkl; fjdk sla; a;sl dkfj asdf; jkl;a as; l;",
                min_wpm=12.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s1_gh",
                title="Center Reach: G & H",
                new_keys=("g", "h"),
                instruction="Stretch index fingers inward to G and H, then immediately return to F and J.",
                drill_text="gg hh gh hg fg jh fghj jhgf glad half dash hall gash hag jag",
                min_wpm=12.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s1_words",
                title="Home Row Words",
                new_keys=(),
                instruction="Put the entire home row together with real English words.",
                drill_text="salad flask glass dad fall ask shall alaska flash halls glad half dash",
                min_wpm=14.0,
                min_accuracy=90.0,
            ),
        ),
    )


def _build_top_row_stage() -> CurriculumStage:
    return CurriculumStage(
        stage_id=2,
        name="Top Row",
        subtitle="Q W E R T  Y U I O P",
        intro_title="Stage 2: Mastering the Top Row",
        intro_body=(
            "Now that your hands rest naturally on the Home Row, you will reach upward "
            "to the Top Row (Q W E R T Y U I O P) and return immediately to the home keys "
            "after each stroke. Move only the designated finger — keep the other fingers anchored."
        ),
        posture_tips=(
            "Reach upward from the knuckles without sliding your entire wrist forward.",
            "Snap each finger back to its home key (A S D F / J K L ;) after pressing.",
            "Use light, even taps — top row reaches should feel effortless.",
        ),
        finger_guide=(
            "Left Pinky → Q   |   Left Ring → W   |   Left Middle → E   |   Left Index → R & T",
            "Right Index → Y & U   |   Right Middle → I   |   Right Ring → O   |   Right Pinky → P",
        ),
        min_wpm=16.0,
        min_accuracy=90.0,
        prefer_numpad=False,
        steps=(
            TutorialStep(
                step_id="s2_intro",
                title="Top Row Overview",
                new_keys=(),
                instruction="Review the top-row finger reaches, then click 'Start Step 1'.",
                drill_text="",
                min_wpm=0.0,
                min_accuracy=0.0,
                is_intro=True,
            ),
            TutorialStep(
                step_id="s2_ei",
                title="Middle Reaches: E & I",
                new_keys=("e", "i"),
                instruction="Reach up with D→E (left middle) and K→I (right middle).",
                drill_text="de ki ee ii ei ie ded kik side like life file idea desk",
                min_wpm=14.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s2_ru",
                title="Index Reaches: R & U",
                new_keys=("r", "u"),
                instruction="Reach up with F→R (left index) and J→U (right index).",
                drill_text="fr ju rr uu ru ur frf juj sure rule user fire fur rush",
                min_wpm=15.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s2_wo",
                title="Ring Reaches: W & O",
                new_keys=("w", "o"),
                instruction="Reach up with S→W (left ring) and L→O (right ring).",
                drill_text="sw lo ww oo wo ow sws lol word work slow flow wood follow",
                min_wpm=15.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s2_qp",
                title="Pinky Reaches: Q & P",
                new_keys=("q", "p"),
                instruction="Reach cleanly with A→Q (left pinky) and ;→P (right pinky).",
                drill_text="aq ;p qq pp qp pq aqa ;p; equip quip paper spark quote",
                min_wpm=15.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s2_ty",
                title="Center Reaches: T & Y",
                new_keys=("t", "y"),
                instruction="Stretch index fingers diagonally to T and Y, then return to F and J.",
                drill_text="ft jy tt yy ty yt ftf jyj type try your story poetry quality",
                min_wpm=16.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s2_words",
                title="Top + Home Review",
                new_keys=(),
                instruction="Combine the home and top rows with smooth real-world words.",
                drill_text="write quiet power tower water report pretty party spirit require",
                min_wpm=16.0,
                min_accuracy=90.0,
            ),
        ),
    )


def _build_bottom_row_stage() -> CurriculumStage:
    return CurriculumStage(
        stage_id=3,
        name="Bottom Row",
        subtitle="Z X C V B  N M , . /",
        intro_title="Stage 3: Conquering the Bottom Row",
        intro_body=(
            "The Bottom Row (Z X C V B N M , . /) completes the alphabetic keyboard. "
            "Notice how the keys slant slightly downward and to the right. Curl each finger "
            "downward cleanly from its home key without dropping your palms."
        ),
        posture_tips=(
            "Keep your wrists lifted slightly so bottom-row reaches do not cramp your fingers.",
            "Return to Home Row immediately after hitting comma, period, or slash.",
            "Maintain steady rhythm across left-hand and right-hand alternations.",
        ),
        finger_guide=(
            "Left Pinky → Z   |   Left Ring → X   |   Left Middle → C   |   Left Index → V & B",
            "Right Index → N & M   |   Right Middle → ,   |   Right Ring → .   |   Right Pinky → /",
        ),
        min_wpm=18.0,
        min_accuracy=90.0,
        prefer_numpad=False,
        steps=(
            TutorialStep(
                step_id="s3_intro",
                title="Bottom Row Overview",
                new_keys=(),
                instruction="Review the bottom-row finger map, then start Step 1.",
                drill_text="",
                min_wpm=0.0,
                min_accuracy=0.0,
                is_intro=True,
            ),
            TutorialStep(
                step_id="s3_ccomma",
                title="Middle Down: C & ,",
                new_keys=("c", ","),
                instruction="Curl D→C (left middle) and K→, (right middle).",
                drill_text="dc k, cc ,, c, ,c class, clear, call, cold, quick, local,",
                min_wpm=16.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s3_vm",
                title="Index Down: V & M",
                new_keys=("v", "m"),
                instruction="Curl F→V (left index) and J→M (right index).",
                drill_text="fv jm vv mm vm mv move, calm, make, home, view, magic, music,",
                min_wpm=17.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s3_xdot",
                title="Ring Down: X & .",
                new_keys=("x", "."),
                instruction="Curl S→X (left ring) and L→. (right ring).",
                drill_text="sx l. xx .. x. .x next. text. exact. box. wax. fix. relax.",
                min_wpm=17.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s3_zslash",
                title="Pinky Down: Z & /",
                new_keys=("z", "/"),
                instruction="Curl A→Z (left pinky) and ;→/ (right pinky).",
                drill_text="az ;/ zz // z/ /z zero/ zone/ size/ gaze/ zip/ jazz/ lazy/",
                min_wpm=17.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s3_bn",
                title="Center Down: B & N",
                new_keys=("b", "n"),
                instruction="Reach inward and down with F→B and J→N.",
                drill_text="fb jn bb nn bn nb number, cabin, bronze, combine, common, balance.",
                min_wpm=18.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s3_words",
                title="Full Alphabet Review",
                new_keys=(),
                instruction="Type full alphabetic sentences with commas and periods.",
                drill_text="zebra, music, magic, cabin, bronze, maximum example, common number.",
                min_wpm=18.0,
                min_accuracy=90.0,
            ),
        ),
    )


def _build_number_row_stage() -> CurriculumStage:
    return CurriculumStage(
        stage_id=4,
        name="Number Row",
        subtitle="1 2 3 4 5  6 7 8 9 0",
        intro_title="Stage 4: The Top Number Row",
        intro_body=(
            "Reaching the Number Row (1–0) requires stretching two rows above Home Row. "
            "Keep at least one anchor finger near the home row so you don't lose your place "
            "when returning from typing dates, quantities, or codes."
        ),
        posture_tips=(
            "Anchor your pinky or opposite hand lightly while reaching up to 1–0.",
            "Keep left index responsible for 4 & 5, and right index for 6 & 7.",
            "Avoid peeking at the numbers — count positions from your home-row anchors.",
        ),
        finger_guide=(
            "Left: Pinky→1  Ring→2  Middle→3  Index→4 & 5",
            "Right: Index→6 & 7  Middle→8  Ring→9  Pinky→0 - =",
        ),
        min_wpm=20.0,
        min_accuracy=90.0,
        prefer_numpad=False,
        steps=(
            TutorialStep(
                step_id="s4_intro",
                title="Number Row Overview",
                new_keys=(),
                instruction="Learn the two-row upward reach for digits 1–0.",
                drill_text="",
                min_wpm=0.0,
                min_accuracy=0.0,
                is_intro=True,
            ),
            TutorialStep(
                step_id="s4_47",
                title="Index Digits: 4 & 7",
                new_keys=("4", "7"),
                instruction="Reach straight up from F→4 and J→7.",
                drill_text="f4 j7 44 77 47 74 474 747 room 47 page 74 item 447",
                min_wpm=18.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s4_38",
                title="Middle Digits: 3 & 8",
                new_keys=("3", "8"),
                instruction="Reach up from D→3 and K→8.",
                drill_text="d3 k8 33 88 38 83 347 874 3848 step 38 code 83",
                min_wpm=18.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s4_29",
                title="Ring Digits: 2 & 9",
                new_keys=("2", "9"),
                instruction="Reach up from S→2 and L→9.",
                drill_text="s2 l9 22 99 29 92 293 892 2029 year 2948 port 92",
                min_wpm=19.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s4_10",
                title="Pinky Digits: 1 & 0",
                new_keys=("1", "0"),
                instruction="Reach up from A→1 and ;→0.",
                drill_text="a1 ;0 11 00 10 01 100 1024 1990 2010 3080 1040",
                min_wpm=19.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s4_56",
                title="Center Digits: 5 & 6",
                new_keys=("5", "6"),
                instruction="Reach inward with F→5 and J→6.",
                drill_text="f5 j6 55 66 56 65 560 456 654 1560 365 256 756",
                min_wpm=20.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s4_mix",
                title="Numbers & Text Mix",
                new_keys=(),
                instruction="Practice real dates, ports, and alphanumeric identifiers.",
                drill_text="year 2026 room 101 port 8080 top 50 step 365 version 4.9",
                min_wpm=20.0,
                min_accuracy=90.0,
            ),
        ),
    )


def _build_shift_punctuation_stage() -> CurriculumStage:
    return CurriculumStage(
        stage_id=5,
        name="Shift & Symbols",
        subtitle="Capitals  ! @ # $ % ^ & * ( )",
        intro_title="Stage 5: Shift Key & Punctuation Symbols",
        intro_body=(
            "Proper touch typing ALWAYS uses opposite-hand Shift: hold Right Shift with your "
            "right pinky when typing a left-hand capital or symbol, and hold Left Shift with "
            "your left pinky for right-hand capitals and symbols."
        ),
        posture_tips=(
            "Never use the same hand for both Shift and the character key.",
            "Release Shift cleanly right after the keystroke so the next letter stays lowercase.",
            "Build smooth muscle memory for quotes, colons, parentheses, and currency symbols.",
        ),
        finger_guide=(
            "Left-hand keys (Q..T, A..G, Z..B, 1..5) → Hold Right Shift",
            "Right-hand keys (Y..P, H..;, N../, 6..0) → Hold Left Shift",
        ),
        min_wpm=22.0,
        min_accuracy=90.0,
        prefer_numpad=False,
        steps=(
            TutorialStep(
                step_id="s5_intro",
                title="Opposite-Hand Shift",
                new_keys=(),
                instruction="Master opposite-hand Shift coordination before starting Step 1.",
                drill_text="",
                min_wpm=0.0,
                min_accuracy=0.0,
                is_intro=True,
            ),
            TutorialStep(
                step_id="s5_caps",
                title="Capitals: Left & Right Shift",
                new_keys=("A", "J"),
                instruction="Use Right Shift for left-hand capitals and Left Shift for right-hand capitals.",
                drill_text="Alice Bob Clara David Emma Frank Grace Henry Julia Kevin Nora",
                min_wpm=20.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s5_sym1",
                title="Symbols: ! @ # $ %",
                new_keys=("!", "@", "#", "$", "%"),
                instruction="Hold Right Shift while reaching digits 1–5 for ! @ # $ %.",
                drill_text="Alert! #1 @home $50 100% #42 user@mail.com $19.99 Save 25%!",
                min_wpm=20.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s5_sym2",
                title="Symbols: ^ & * ( )",
                new_keys=("^", "&", "*", "(", ")"),
                instruction="Hold Left Shift while reaching digits 6–0 for ^ & * ( ).",
                drill_text="(alpha & beta) *note* 2^8 (100%) (ready) A&B (test_1)",
                min_wpm=20.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s5_punct",
                title="Quotes, Colons & Questions",
                new_keys=(":", '"', "?", "-"),
                instruction="Combine colons, quotes, question marks, and dashes smoothly.",
                drill_text='Wait: did she say "Yes?" Check #1 - "Ready!" Why? Because.',
                min_wpm=22.0,
                min_accuracy=90.0,
            ),
        ),
    )


def _build_numpad_stage() -> CurriculumStage:
    return CurriculumStage(
        stage_id=6,
        name="Numeric Keypad",
        subtitle="Numpad 0-9  + - * / .",
        intro_title="Stage 6: High-Speed Numeric Keypad",
        intro_body=(
            "The numeric keypad is built for rapid data entry using just your right hand. "
            "Your home keys on the numpad are 4 (Index), 5 (Middle — with the tactile bump), "
            "and 6 (Ring), with your Thumb resting on 0 and Pinky handling Enter, +, and -."
        ),
        posture_tips=(
            "Find the tactile bump on the 5 key with your right middle finger.",
            "Keep your wrist straight and tap 0 cleanly with the side of your right thumb.",
            "Ensure NumLock is enabled when practicing on your physical keyboard.",
        ),
        finger_guide=(
            "Thumb → 0   |   Index → 1 4 7   |   Middle → 2 5 8 /",
            "Ring → 3 6 9 . *   |   Pinky → + - Enter",
        ),
        min_wpm=24.0,
        min_accuracy=90.0,
        prefer_numpad=True,
        steps=(
            TutorialStep(
                step_id="s6_intro",
                title="Numpad Home: 4 5 6",
                new_keys=(),
                instruction="Place Index on 4, Middle on 5, Ring on 6, Thumb on 0.",
                drill_text="",
                min_wpm=0.0,
                min_accuracy=0.0,
                is_intro=True,
            ),
            TutorialStep(
                step_id="s6_456",
                title="Numpad Home: 4 5 6",
                new_keys=("4", "5", "6"),
                instruction="Anchor on 4 5 6 and build fast rhythm.",
                drill_text="44 55 66 456 654 45 56 46 546 645 445 556 664",
                min_wpm=22.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s6_789",
                title="Upper Numpad: 7 8 9",
                new_keys=("7", "8", "9"),
                instruction="Reach up from 4 5 6 to 7 8 9 and return.",
                drill_text="47 58 69 789 987 478 589 697 745 856 964 7890",
                min_wpm=22.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s6_1230",
                title="Lower Numpad: 1 2 3 & 0 .",
                new_keys=("1", "2", "3", "0", "."),
                instruction="Curl down to 1 2 3, tap 0 with thumb, and . with ring finger.",
                drill_text="41 52 63 123 321 100 205 3.14 42.50 10.25 99.90 0.75",
                min_wpm=24.0,
                min_accuracy=90.0,
            ),
            TutorialStep(
                step_id="s6_ops",
                title="Math Operators: + - * / =",
                new_keys=("+", "-", "*", "/", "="),
                instruction="Combine digits with math operators for spreadsheet fluency.",
                drill_text="10+25=35 96/12=8 15*4=60 200-45=155 512+256=768 88.5*2=177",
                min_wpm=24.0,
                min_accuracy=90.0,
            ),
        ),
    )


def _build_mixed_review_stage() -> CurriculumStage:
    return CurriculumStage(
        stage_id=7,
        name="Mixed Review",
        subtitle="Sentences, Paragraphs & Flow",
        intro_title="Stage 7: Real-World Mixed Mastery",
        intro_body=(
            "You have learned every zone of the keyboard. This final stage focuses on smooth "
            "word transitions, consistent cadence across multi-sentence paragraphs, and "
            "real-world text combining capitals, numbers, and punctuation."
        ),
        posture_tips=(
            "Read one or two words ahead of your cursor for seamless flow.",
            "Keep your breathing relaxed and your cadence even — consistency beats bursts.",
            "Aim for 96%+ accuracy as your speed climbs.",
        ),
        finger_guide=(
            "Full 10-finger touch typing across all rows, opposite-hand Shift, and numbers.",
        ),
        min_wpm=26.0,
        min_accuracy=92.0,
        prefer_numpad=False,
        steps=(
            TutorialStep(
                step_id="s7_intro",
                title="Flow & Cadence",
                new_keys=(),
                instruction="Prepare for real-world sentences and paragraph flow.",
                drill_text="",
                min_wpm=0.0,
                min_accuracy=0.0,
                is_intro=True,
            ),
            TutorialStep(
                step_id="s7_sentences",
                title="Everyday Sentences",
                new_keys=(),
                instruction="Type natural sentences with balanced punctuation and capitals.",
                drill_text=(
                    "Morning light filled the quiet studio. She opened her laptop, checked "
                    "three notes, and began writing with calm, steady focus."
                ),
                min_wpm=24.0,
                min_accuracy=92.0,
            ),
            TutorialStep(
                step_id="s7_tech",
                title="Work & Numbers Mix",
                new_keys=(),
                instruction="Blend prose, numbers, and everyday symbols without breaking stride.",
                drill_text=(
                    "Report #14 is due at 09:30 AM! Total budget: $1,250.00 (up 12% from Q3). "
                    "Send updates to team@local.org before Friday."
                ),
                min_wpm=25.0,
                min_accuracy=92.0,
            ),
            TutorialStep(
                step_id="s7_paragraph",
                title="Paragraph Endurance",
                new_keys=(),
                instruction="Maintain consistency and 92%+ accuracy across a full paragraph.",
                drill_text=(
                    "Great typing feels like playing a familiar instrument. Instead of thinking "
                    "about individual letters, your fingers recognize whole words and common "
                    "patterns. Keep your shoulders loose, trust your training, and enjoy the flow."
                ),
                min_wpm=26.0,
                min_accuracy=92.0,
            ),
        ),
    )


STAGES: dict[int, CurriculumStage] = {
    1: _build_home_row_stage(),
    2: _build_top_row_stage(),
    3: _build_bottom_row_stage(),
    4: _build_number_row_stage(),
    5: _build_shift_punctuation_stage(),
    6: _build_numpad_stage(),
    7: _build_mixed_review_stage(),
}


def get_stages() -> list[CurriculumStage]:
    """Return ordered list of all available curriculum stages."""
    return [STAGES[k] for k in sorted(STAGES)]


def get_stage(stage_id: int) -> CurriculumStage:
    """Return a stage by ID, falling back to Stage 1."""
    return STAGES.get(stage_id, STAGES[1])


def generate_row_test_text(
    stage_id: int,
    duration_seconds: int = 60,
    layout_id: str = "qwerty",
    rng: random.Random | None = None,
) -> str:
    """Generate a row-specific timed test passage long enough for fast typists."""
    rand = rng or random.Random()
    # Up to ~160 WPM * minutes * 1.3 buffer
    target_words = max(45, int((duration_seconds / 60.0) * 180))

    if stage_id == 6:
        from app.data.word_lists import ROW_SEED_WORDS

        seeds = ROW_SEED_WORDS[6]
        return " ".join(rand.choice(seeds) for _ in range(target_words))

    pool, priority = get_stage_word_pool(stage_id, layout_id)
    words: list[str] = []
    for i in range(target_words):
        if stage_id == 4 and i % 4 == 1:
            words.append(str(rand.randint(10, 999)))
        elif stage_id == 5 and i % 5 == 0:
            w = rand.choice(priority or pool).capitalize()
            words.append(w + rand.choice(["!", "?", ",", ".", ":"]))
        else:
            words.append(rand.choice(priority if (priority and rand.random() < 0.75) else pool))
    return " ".join(words)


def generate_feedback_message(
    snapshot: MetricsSnapshot,
    engine: TypingEngine,
    passed: bool,
    min_wpm: float,
    min_accuracy: float,
) -> str:
    """Generate a friendly, actionable post-lesson feedback message."""
    # Find weakest key (highest error rate with >= 2 attempts, or slowest average latency)
    weakest_key = ""
    worst_score = -1.0
    for ch, stat in engine.key_stats.items():
        if ch in (" ", "\n") or stat.attempts < 2:
            continue
        err_rate = stat.errors / stat.attempts
        score = err_rate * 100.0 + (stat.avg_latency_ms / 120.0)
        if stat.errors > 0 and score > worst_score:
            worst_score = score
            weakest_key = ch

    if passed:
        if snapshot.accuracy >= 98.0:
            base = "Outstanding precision!"
        elif weakest_key:
            base = f"Great job! Slow down slightly on '{weakest_key}' next time."
        else:
            base = "Great job! Your rhythm is getting smoother."
        return f"{base} ({snapshot.net_wpm:.0f} WPM, {snapshot.accuracy:.1f}% accuracy)"

    reasons: list[str] = []
    if snapshot.accuracy < min_accuracy:
        reasons.append(f"aim for {min_accuracy:.0f}% accuracy (got {snapshot.accuracy:.1f}%)")
    if snapshot.net_wpm < min_wpm:
        reasons.append(f"reach {min_wpm:.0f} WPM (got {snapshot.net_wpm:.0f} WPM)")
    advice = f" Focus on '{weakest_key}'." if weakest_key else ""
    return f"Keep practicing — {' and '.join(reasons)}.{advice}"


def evaluate_stage_result(
    snapshot: MetricsSnapshot, min_wpm: float, min_accuracy: float
) -> tuple[bool, int]:
    """Return (passed, stars) for a lesson or row test."""
    passed = snapshot.net_wpm >= min_wpm and snapshot.accuracy >= min_accuracy
    stars = calculate_stars(snapshot.net_wpm, snapshot.accuracy, min_wpm, min_accuracy)
    return passed, stars
