import re
from sympy import sympify, simplify
from sympy.core.sympify import SympifyError

def normalize(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()

def score_answer(answer_text, rubric_items, max_marks):
    """Transparent baseline scorer: criterion keyword coverage.
    It does not claim to understand every paraphrase; teacher review is recommended.
    """
    text = normalize(answer_text)
    earned = 0.0
    notes = []
    for item in rubric_items:
        terms = [normalize(x) for x in item.keywords.split("|") if normalize(x)]
        hits = [term for term in terms if term in text]
        if hits:
            # Partial credit within a criterion, capped at its assigned marks.
            fraction = min(1.0, len(hits) / max(1, min(2, len(terms))))
            mark = round(item.marks * fraction, 2)
            earned += mark
            notes.append(f"{item.criterion}: {mark:g}/{item.marks:g} marks (matched: {', '.join(hits)}).")
        else:
            notes.append(f"{item.criterion}: 0/{item.marks:g} marks (expected concept not detected).")
    earned = min(float(max_marks), round(earned, 2))
    return earned, " ".join(notes) if notes else "No rubric criteria were configured."

def equations_equivalent(student_expr, expected_expr):
    """Compare simple SymPy-compatible expressions. Returns None if unsupported."""
    if not student_expr or not expected_expr:
        return None
    try:
        left = sympify(student_expr.replace("^", "**"))
        right = sympify(expected_expr.replace("^", "**"))
        return simplify(left - right) == 0
    except (SympifyError, SyntaxError, TypeError, ValueError):
        return None
