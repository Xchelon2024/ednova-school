"""Read and check a bulk-upload spreadsheet without saving anything.

The same checks run for the preview and again for the real import, so what you
saw in the preview is what gets imported.
"""
import datetime
import re

import pandas as pd
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models.functions import Lower

from apps.accounts.models import User

from .models import Student

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ROWS = 1000

REQUIRED = [
    "first_name", "last_name", "email", "date_of_birth", "gender",
    "address", "guardian_name", "guardian_phone", "guardian_relationship",
]
OPTIONAL = [
    "state_of_origin", "local_government", "blood_group", "genotype",
    "religion", "guardian_email", "guardian_address",
]
CHOICE_FIELDS = ["gender", "blood_group", "genotype", "religion", "guardian_relationship"]


class SheetError(Exception):
    """The whole file is unusable (wrong type, missing columns, too big)."""


def _choice_lookup(field):
    """Accept either the stored value or the label, in any capitalisation."""
    lookup = {}
    for value, label in Student._meta.get_field(field).flatchoices:
        lookup[str(value).strip().lower()] = value
        lookup[str(label).strip().lower()] = value
    return lookup


def _options_text(field):
    return ", ".join(str(label) for _, label in Student._meta.get_field(field).flatchoices)


def read_sheet(uploaded):
    name = (uploaded.name or "").lower()
    if uploaded.size > MAX_FILE_BYTES:
        raise SheetError("That file is too large. The limit is 5 MB.")
    try:
        if name.endswith(".csv"):
            df = pd.read_csv(uploaded, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        elif name.endswith(".xlsx"):
            df = pd.read_excel(uploaded, dtype=str, keep_default_na=False)
        else:
            raise SheetError("Upload an Excel (.xlsx) or CSV file.")
    except SheetError:
        raise
    except Exception:
        raise SheetError("That file could not be read. Check that it is a real Excel or CSV file.")

    df.columns = [re.sub(r"\s+", "_", str(c).strip().lower()) for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise SheetError("The file is missing these columns: " + ", ".join(missing) + ".")

    rows = []
    for index, record in enumerate(df.to_dict("records")):
        values = {k: ("" if v is None else str(v).strip()) for k, v in record.items()}
        if not any(values.values()):
            continue  # blank line
        rows.append((index + 2, values))  # +2: spreadsheet row 1 is the header
    if not rows:
        raise SheetError("The file has no students in it.")
    if len(rows) > MAX_ROWS:
        raise SheetError(f"The file has {len(rows)} students. Upload at most {MAX_ROWS} at a time.")
    return rows


def _parse_date(raw):
    """2012-05-14 (also with a time on the end), or 14/05/2012 written day first."""
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T].*)?$", raw)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.match(r"^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})$", raw)
        if not m:
            return None
        d, mo, y = map(int, m.groups())
    try:
        return datetime.date(y, mo, d)
    except ValueError:
        return None


def _fix_phone(raw):
    """Spreadsheets drop the leading 0 from phone numbers stored as numbers."""
    phone = re.sub(r"\.0$", "", raw.replace(" ", ""))
    if re.fullmatch(r"[789]\d{9}", phone):
        phone = "0" + phone
    return phone


def check_rows(rows):
    """Return a list of dicts: {row, name, email, errors, data}. data is None when there are errors."""
    emails = {v.get("email", "").lower() for _, v in rows if v.get("email")}
    taken = set(
        User.objects.annotate(e=Lower("email")).filter(e__in=emails).values_list("e", flat=True)
    )
    lookups = {f: _choice_lookup(f) for f in CHOICE_FIELDS}
    seen = {}
    today = datetime.date.today()
    results = []

    for number, v in rows:
        errors = []
        data = {}

        for field in REQUIRED:
            if not v.get(field):
                errors.append(f"{field.replace('_', ' ').capitalize()} is empty.")

        for field in ("first_name", "last_name", "guardian_name"):
            data[field] = v.get(field, "")
        data["address"] = v.get("address", "")
        for field in ("state_of_origin", "local_government", "guardian_address"):
            data[field] = v.get(field, "")

        # Email
        email = v.get("email", "")
        if email:
            try:
                validate_email(email)
            except ValidationError:
                errors.append(f"'{email}' is not a valid email address.")
            else:
                low = email.lower()
                if low in taken:
                    errors.append("This email already belongs to another account.")
                elif low in seen:
                    errors.append(f"Same email as row {seen[low]}.")
                else:
                    seen[low] = number
        data["email"] = email

        guardian_email = v.get("guardian_email", "")
        if guardian_email:
            try:
                validate_email(guardian_email)
            except ValidationError:
                errors.append(f"Guardian email '{guardian_email}' is not valid.")
        data["guardian_email"] = guardian_email

        # Date of birth
        raw_dob = v.get("date_of_birth", "")
        if raw_dob:
            dob = _parse_date(raw_dob)
            if dob is None:
                errors.append(f"Date of birth '{raw_dob}' is not a date. Use 2012-05-14 or 14/05/2012.")
            elif dob > today:
                errors.append("Date of birth is in the future.")
            else:
                data["date_of_birth"] = dob

        # Choice fields: gender and relationship are required, the rest may be blank
        for field in CHOICE_FIELDS:
            raw = v.get(field, "")
            if not raw:
                data[field] = ""
                continue
            match = lookups[field].get(raw.lower())
            if match is None:
                errors.append(
                    f"{field.replace('_', ' ').capitalize()} '{raw}' is not recognised. Use one of: {_options_text(field)}."
                )
            else:
                data[field] = match

        # Phone
        phone = _fix_phone(v.get("guardian_phone", ""))
        if phone and len(phone) > Student._meta.get_field("guardian_phone").max_length:
            errors.append("Guardian phone number is too long.")
        data["guardian_phone"] = phone

        # Lengths
        for field, value in data.items():
            try:
                limit = Student._meta.get_field(field).max_length
            except Exception:
                limit = 150 if field in ("first_name", "last_name") else None
            if limit and isinstance(value, str) and len(value) > limit:
                errors.append(f"{field.replace('_', ' ').capitalize()} is too long (limit {limit} characters).")

        results.append(
            {
                "row": number,
                "name": f"{v.get('first_name', '')} {v.get('last_name', '')}".strip() or "(no name)",
                "email": email,
                "errors": errors,
                "data": None if errors else data,
            }
        )
    return results
