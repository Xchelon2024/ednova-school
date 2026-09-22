# apps/results/grading.py

from decimal import Decimal


GRADE_SCALE = [
    (80, "A1", "Excellent"),
    (75, "B2", "Very Good"),
    (70, "B3", "Very Good"),
    (65, "C4", "Good"),
    (60, "C5", "Good"),
    (55, "C6", "Fairly Good"),
    (50, "D7", "Fair"),
    (45, "E8", "Fair"),
    (0, "F9", "Fail"),
]


def calculate_grade(total, maximum):
    """
    Calculate grade and remark based on percentage.

    Example:
        total = 75
        maximum = 100

        returns:
        {
            "percentage": Decimal("75.00"),
            "grade": "B2",
            "remark": "Very Good",
        }
    """

    if total is None or maximum is None:
        return {
            "percentage": Decimal("0.00"),
            "grade": "",
            "remark": "",
        }

    total = Decimal(str(total))
    maximum = Decimal(str(maximum))

    if maximum <= 0:
        return {
            "percentage": Decimal("0.00"),
            "grade": "",
            "remark": "",
        }

    percentage = (total / maximum) * Decimal("100")

    percentage = percentage.quantize(
        Decimal("0.01")
    )

    for minimum, grade, remark in GRADE_SCALE:

        if percentage >= Decimal(str(minimum)):
            return {
                "percentage": percentage,
                "grade": grade,
                "remark": remark,
            }

    return {
        "percentage": percentage,
        "grade": "F9",
        "remark": "Fail",
    }