"""Pure helpers with no Django imports, so they are easy to test."""
import re


def rank_students(averages, complete_ids):
    """
    averages: {student_id: average_percentage}
    complete_ids: ids of students whose every subject has results.

    Only complete students are ranked, so nobody is placed above or below
    classmates on the strength of a partly finished sheet. Ties share a rank
    (1, 2, 2, 4).
    """
    ranked = sorted(
        ((round(float(avg), 2), sid) for sid, avg in averages.items() if sid in complete_ids),
        key=lambda pair: -pair[0],
    )
    positions = {}
    rank, previous = 0, None
    for index, (avg, sid) in enumerate(ranked):
        if avg != previous:
            rank = index + 1
            previous = avg
        positions[sid] = rank
    return positions


def ordinal(n):
    n = int(n)
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def term_slot(term_name):
    """Return 1, 2 or 3 for names like 'First Term', '2nd Term', 'Third term'."""
    name = (term_name or "").lower()
    if re.search(r"\b(first|1st|1)\b", name):
        return 1
    if re.search(r"\b(second|2nd|2)\b", name):
        return 2
    if re.search(r"\b(third|3rd|3)\b", name):
        return 3
    return None
