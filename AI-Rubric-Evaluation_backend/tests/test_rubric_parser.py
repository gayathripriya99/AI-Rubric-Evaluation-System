import pytest

from rag.rubric_parser import parse_rubric


FIFO_RUBRIC = (
    "- Correctly expand FIFO: 3 marks.\n"
    "- Explain older stock first: 4 marks.\n"
    "- Explain how it reduces food waste: 3 marks."
)

FREE_TEXT_RUBRIC = (
    "Evaluate understanding of demand forecasting, purchasing "
    "and receiving stock, inventory records, FIFO or FEFO rotation, "
    "storage practices, supplier coordination, and stock control. "
    "Award marks based on accuracy, completeness, and practical application."
)


def test_parses_explicit_fifo_criteria():
    result = parse_rubric(FIFO_RUBRIC, 10)

    assert result["status"] == "valid"
    assert result["total_marks"] == 10
    assert len(result["criteria"]) == 3
    assert [item["max_marks"] for item in result["criteria"]] == [
        3.0, 4.0, 3.0
    ]


def test_preserves_existing_free_text_rubric():
    result = parse_rubric(FREE_TEXT_RUBRIC, 10)

    assert result["status"] == "unstructured"
    assert result["criteria"] == []


def test_rejects_incorrect_total():
    rubric = (
        "- Correct definition: 3 marks.\n"
        "- Explain the concept: 4 marks."
    )

    result = parse_rubric(rubric, 10)

    assert result["status"] == "invalid"
    assert result["total_marks"] == 7


def test_rejects_duplicate_criteria():
    rubric = (
        "- Correct definition: 5 marks.\n"
        "- Correct definition: 5 marks."
    )

    result = parse_rubric(rubric, 10)

    assert result["status"] == "invalid"
    assert "Duplicate" in result["message"]


def test_accepts_decimal_mark_allocations():
    rubric = (
        "- Criterion A: 2.5 marks.\n"
        "- Criterion B: 7.5 marks."
    )

    result = parse_rubric(rubric, 10)

    assert result["status"] == "valid"
    assert result["total_marks"] == 10


@pytest.mark.parametrize("maximum", [0, -1, True, float("inf"), float("nan")])
def test_rejects_invalid_maximum_scores(maximum):
    with pytest.raises(ValueError):
        parse_rubric(FIFO_RUBRIC, maximum)


@pytest.mark.parametrize("rubric", ["", "   ", None])
def test_rejects_empty_rubrics(rubric):
    with pytest.raises(ValueError):
        parse_rubric(rubric, 10)
