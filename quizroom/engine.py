"""Scoring, question parsing and standings for quizroom-forge."""

import random
import time

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
MIN_TIME_FACTOR = 0.4
STREAK_BONUS = 50
STREAK_CAP = 5
FIRST_BLOOD_BONUS = 100
MAX_CHOICES = 6


def now_ms():
    """Milliseconds since the epoch."""
    return int(time.time() * 1000)


def make_code(rng=None):
    """Six character room code that avoids ambiguous characters."""
    rng = rng or random.SystemRandom()
    return "".join(rng.choice(CODE_ALPHABET) for _ in range(6))


def make_token(rng=None):
    """Opaque token used to authenticate the host or a player."""
    rng = rng or random.SystemRandom()
    return "".join(rng.choice("0123456789abcdef") for _ in range(24))


def time_points(base_points, ms_taken, duration_ms):
    """Points for a correct answer, scaled by how fast it was given."""
    if duration_ms <= 0:
        fraction = 1.0
    else:
        fraction = (duration_ms - ms_taken) / float(duration_ms)
        fraction = max(0.0, min(1.0, fraction))
    factor = MIN_TIME_FACTOR + (1.0 - MIN_TIME_FACTOR) * fraction
    return int(round(base_points * factor))


def score_answer(is_correct, ms_taken, duration_ms, base_points, streak_after):
    """Return (points, streak_bonus) for a single answer."""
    if not is_correct:
        return 0, 0
    points = time_points(base_points, ms_taken, duration_ms)
    bonus = STREAK_BONUS * min(max(streak_after, 0), STREAK_CAP)
    return points + bonus, bonus


def scoring_summary():
    """Machine readable description of the scoring rules for the UI."""
    return {
        "base_points": "Each correct answer is worth the room base points.",
        "speed": "Points scale between 40 percent and 100 percent of base by remaining time.",
        "streak": "Consecutive correct answers add 50 points each, capped at five in a row.",
        "first_blood": "The fastest correct answer of a question earns a 100 point bonus.",
        "wrong": "A wrong answer scores nothing and breaks the streak.",
    }


def _clean(text):
    """Collapse whitespace in a value."""
    return " ".join(str(text or "").split())


def _strip_choice_prefix(text):
    """Remove a bullet or letter prefix from a choice line."""
    line = str(text or "").strip()
    if line[:1] in ("-", "*", "+", "\u2022"):
        return line[1:].strip()
    if len(line) > 2 and line[0].isalpha() and line[1] in ").":
        return line[2:].strip()
    return line


def _new_question(prompt):
    return {"prompt": prompt.strip(), "choices": [], "answer": None, "explanation": ""}


def _resolve_index(answer, choices):
    """Turn an answer line into a zero based choice index."""
    if not answer or not choices:
        return None
    value = _strip_choice_prefix(answer).strip()
    if len(value) == 1 and value.isalpha():
        index = ord(value.upper()) - ord("A")
        if 0 <= index < len(choices):
            return index
    if value.isdigit():
        number = int(value)
        if 1 <= number <= len(choices):
            return number - 1
    low = value.lower()
    for index, choice in enumerate(choices):
        if choice.lower() == low:
            return index
    for index, choice in enumerate(choices):
        if len(low) >= 3 and choice.lower().startswith(low):
            return index
    return None


def parse_custom_questions(text):
    """Parse pasted questions into question dictionaries.

    Two shapes are supported:

        Q: prompt
        - choice one
        - choice two
        Answer: 2
        Explain: why it matters

    and the same without the Q prefix, where the first line is the prompt.
    """
    questions = []
    current = None
    for raw in str(text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        low = line.lower()
        if low.startswith("question:") or low.startswith("q:"):
            current = _new_question(line.split(":", 1)[1])
            questions.append(current)
            continue
        if current is None:
            current = _new_question(line)
            questions.append(current)
            continue
        if low.startswith("answer:") or low.startswith("correct:") or low.startswith("correct answer:"):
            current["answer"] = line.split(":", 1)[1].strip()
            continue
        if low.startswith("explain:") or low.startswith("explanation:") or low.startswith("note:"):
            current["explanation"] = line.split(":", 1)[1].strip()
            continue
        stripped = _strip_choice_prefix(line)
        if stripped != line and stripped:
            current["choices"].append(stripped)
            continue
        if not current["choices"]:
            current["prompt"] = (current["prompt"] + " " + line).strip()
    parsed = []
    for item in questions:
        prompt = _clean(item["prompt"])
        choices = [_clean(choice) for choice in item["choices"]]
        choices = [choice for choice in choices if choice]
        index = _resolve_index(item["answer"], choices)
        if not prompt or len(choices) < 2 or index is None or index >= len(choices):
            continue
        parsed.append({
            "prompt": prompt,
            "choices": choices[:MAX_CHOICES],
            "correct_index": index,
            "explanation": _clean(item["explanation"]),
        })
    return parsed


def prepare_questions(items, shuffle=True, rng=None):
    """Return question dictionaries with choices shuffled and index moved."""
    rng = rng or random.SystemRandom()
    prepared = []
    for item in items:
        prompt = item.get("prompt", item.get("q", ""))
        explanation = item.get("explanation", item.get("e", ""))
        choices = list(item.get("choices") or item.get("c") or [])
        source_index = int(item.get("correct_index", item.get("a", 0)))
        correct = source_index
        if shuffle:
            pairs = list(enumerate(choices))
            rng.shuffle(pairs)
            choices = [text for _, text in pairs]
            correct = next(position for position, (original, _) in enumerate(pairs) if original == source_index)
        prepared.append({
            "prompt": prompt,
            "choices": choices,
            "correct_index": correct,
            "explanation": explanation,
        })
    return prepared


def build_standings(rows):
    """Rank players by score, then by correct answers, then by name."""
    items = []
    for row in rows:
        item = dict(row)
        correct = int(item.get("correct") or 0)
        wrong = int(item.get("wrong") or 0)
        answered = correct + wrong
        item["correct"] = correct
        item["wrong"] = wrong
        item["accuracy"] = round(100.0 * correct / answered, 1) if answered else 0.0
        items.append(item)
    items.sort(key=lambda item: (-int(item.get("score") or 0), -int(item.get("correct") or 0), str(item.get("name") or "").lower()))
    for position, item in enumerate(items):
        item["rank"] = position + 1
    return items
