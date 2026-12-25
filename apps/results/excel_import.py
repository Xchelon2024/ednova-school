"""Read scores from a filled-in copy of the exported score sheet. Nothing is saved here."""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import openpyxl

MAX_BYTES = 2 * 1024 * 1024


class SheetError(Exception):
    pass


def _text(value):
    return str(value if value is not None else "").strip()


def read_scores(uploaded, sheet, assessments, students):
    """students: {admission number: (student_subject_id, name)}"""
    if not uploaded.name.lower().endswith(".xlsx"):
        raise SheetError("Upload an Excel (.xlsx) file.")
    if uploaded.size > MAX_BYTES:
        raise SheetError("That file is too big. Upload the score sheet you downloaded.")
    try:
        wb = openpyxl.load_workbook(uploaded, data_only=True, read_only=True)
        ws = wb["Score Sheet"] if "Score Sheet" in wb.sheetnames else wb.active
        grid = [list(row) for row in ws.iter_rows(max_row=2000, max_col=30, values_only=True)]
    except Exception:
        raise SheetError("That file could not be read. Check that it is a real Excel file.")

    # The top two lines say which subject, class, arm and term the file is for.
    ts = sheet.teacher_subject
    title = f"{ts.subject.name.upper()} \u2014 SUBJECT SCORE SHEET"
    meta = (
        f"Class: {ts.academic_class} | Arm: {ts.class_arm} | "
        f"Session: {sheet.academic_session} | Term: {sheet.academic_term.name} |"
    )
    if len(grid) < 4 or _text(grid[0][0]) != title or not _text(grid[1][0]).startswith(meta):
        raise SheetError(
            "This file is not the score sheet for this subject, class and term. "
            "Press Export Excel on this page, fill that file in and upload it."
        )

    header = [_text(v).upper() for v in grid[3]]
    if "ADMISSION NO." not in header:
        raise SheetError("The column headings were changed. Download a fresh sheet and try again.")
    admission_col = header.index("ADMISSION NO.")
    columns = [(a, header.index(a.name.upper())) for a in assessments if a.name.upper() in header]
    missing = [a.name for a in assessments if a.name.upper() not in header]
    if missing:
        raise SheetError(f"The file has no column for: {', '.join(missing)}. Download a fresh sheet.")

    rows, problems, seen = [], [], set()
    for number, line in enumerate(grid[5:], start=6):  # data starts on spreadsheet row 6
        admission = _text(line[admission_col])
        if not admission:
            continue
        if admission not in students:
            problems.append(f"Row {number}: {admission} is not in this class.")
            continue
        if admission in seen:
            problems.append(f"Row {number}: {admission} appears twice. Only the first row was used.")
            continue
        seen.add(admission)
        ss_id, name = students[admission]

        scores = {}
        for asm, col in columns:
            raw = _text(line[col])
            if not raw:
                continue  # an empty cell leaves the score already on screen
            try:
                score = Decimal(raw)
            except InvalidOperation:
                problems.append(f"{name}, {asm.name}: '{raw}' is not a number.")
                continue
            if not score.is_finite() or score < 0 or score > asm.score:
                problems.append(f"{name}, {asm.name}: {raw} must be between 0 and {asm.score}.")
                continue
            scores[str(asm.id)] = float(score.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        if scores:
            rows.append({"student_subject_id": ss_id, "scores": scores})

    return rows, problems
