import math
import re


CRITERION_PATTERN = re.compile(
    r"^\s*[-*]\s*(.+?)\s*:\s*(\d+(?:\.\d+)?)\s*marks?\.?\s*$",
    re.IGNORECASE
)


def parse_rubric(rubric: str, max_score: float) -> dict:
    if not isinstance(rubric, str) or not rubric.strip():
        raise ValueError("Rubric must be a non-empty string.")

    if (
        isinstance(max_score, bool)
        or not isinstance(max_score, (int, float))
        or not math.isfinite(max_score)
        or max_score <= 0
    ):
        raise ValueError("Maximum score must be positive and finite.")

    criteria = []
    non_empty_lines = [
        line.strip()
        for line in rubric.splitlines()
        if line.strip()
    ]

    for line in non_empty_lines:
        match = CRITERION_PATTERN.match(line)

        if match:
            criteria.append({
                "criterion": match.group(1).strip(),
                "max_marks": float(match.group(2))
            })

    if not criteria:
        return {
            "status": "unstructured",
            "criteria": [],
            "total_marks": None,
            "message": "No explicit criterion mark allocations found."
        }

    names = [item["criterion"].casefold() for item in criteria]

    if len(names) != len(set(names)):
        return {
            "status": "invalid",
            "criteria": criteria,
            "total_marks": sum(item["max_marks"] for item in criteria),
            "message": "Duplicate criterion names found."
        }

    if any(item["max_marks"] <= 0 for item in criteria):
        return {
            "status": "invalid",
            "criteria": criteria,
            "total_marks": sum(item["max_marks"] for item in criteria),
            "message": "Every criterion must have positive marks."
        }

    total_marks = sum(item["max_marks"] for item in criteria)

    if not math.isclose(
        total_marks,
        max_score,
        rel_tol=0,
        abs_tol=0.01
    ):
        return {
            "status": "invalid",
            "criteria": criteria,
            "total_marks": total_marks,
            "message": (
                f"Criterion marks total {total_marks}, "
                f"but question maximum is {max_score}."
            )
        }

    return {
        "status": "valid",
        "criteria": criteria,
        "total_marks": total_marks,
        "message": "Explicit criterion allocations are valid."
    }
