"""The preparation logic of LessonPrep.

These functions only work on lists and dicts (no files, no Flask), so they
are easy to read, test, and explain. The rule is deliberately simple:

    An ACTIVE difficulty that appears in AT LEAST TWO lessons is "recurring"
    and is highlighted before the next lesson.

The tutor can always see which lessons triggered it, mark it resolved,
or ignore it and choose another focus.
"""
import re

RECURRING_THRESHOLD = 2   # number of lessons before a difficulty is highlighted
MAX_TAGS = 5              # difficulties per lesson
MAX_TAG_LENGTH = 40


def parse_difficulties(text):
    """Turn "Past tense, past  TENSE , articles" into ["past tense", "articles"].

    Lower case and single spaces, so the same difficulty typed in two lessons
    is recognised as the same tag. Duplicates are removed, order is kept.
    Returns (tags, error_message_or_None).
    """
    tags = []
    for raw in text.split(","):
        tag = re.sub(r"\s+", " ", raw).strip().lower()
        if not tag:
            continue
        if len(tag) > MAX_TAG_LENGTH:
            return [], f"Each difficulty must be {MAX_TAG_LENGTH} characters or less."
        if tag not in tags:
            tags.append(tag)
    if len(tags) > MAX_TAGS:
        return [], f"Enter at most {MAX_TAGS} difficulties per lesson."
    return tags, None


def recurring_difficulties(lessons, resolved):
    """Return the recurring, still-active difficulties of ONE student.

    lessons:  that student's lessons (each has a "difficulties" list)
    resolved: tags the tutor marked as resolved

    Result: [{"tag": "past tense", "lessons": [lesson, lesson, ...]}, ...]
    sorted with the most frequent difficulty first.
    """
    seen = {}  # tag -> list of lessons where it appeared
    for lesson in lessons:
        for tag in lesson.get("difficulties", []):
            seen.setdefault(tag, []).append(lesson)

    result = [
        {"tag": tag, "lessons": found}
        for tag, found in seen.items()
        if len(found) >= RECURRING_THRESHOLD and tag not in resolved
    ]
    result.sort(key=lambda item: (-len(item["lessons"]), item["tag"]))
    return result


def all_difficulties(lessons, resolved):
    """Every difficulty of one student with its count and status,
    for the student page (recurring or not, active or resolved)."""
    counts = {}
    for lesson in lessons:
        for tag in lesson.get("difficulties", []):
            counts[tag] = counts.get(tag, 0) + 1
    return [
        {"tag": tag, "count": n, "resolved": tag in resolved,
         "recurring": n >= RECURRING_THRESHOLD and tag not in resolved}
        for tag, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
