
import json
from types import SimpleNamespace
from pydantic import ValidationError
import pytest

from rag import evaluator


FIFO_RUBRIC = (
    "- Correctly expand FIFO: 3 marks.\n"
    "- Explain older stock first: 4 marks.\n"
    "- Explain how it reduces food waste: 3 marks."
)


def make_response(criteria, score):
    return json.dumps({
        "score": score,
        "criterion_scores": criteria,
        "strengths": ["Correct FIFO definition"],
        "missing_concepts": [],
        "feedback": "Evaluation feedback.",
        "improvement_suggestion": "Explain the benefits."
    })


def criterion(name, awarded, maximum):
    return {
        "criterion": name,
        "awarded_marks": awarded,
        "max_marks": maximum,
        "explanation": "Mock evidence explanation."
    }


@pytest.fixture
def mock_evaluator(monkeypatch):
    captured = {}

    class FakeLLM:
        def invoke(self, prompt):
            return SimpleNamespace(content=captured["response"])

    monkeypatch.setattr(evaluator, "llm", FakeLLM())
    monkeypatch.setattr(
        evaluator,
        "retrieve_relevant_context",
        lambda *args, **kwargs: []
    )

    return captured


def test_fifo_scoring_uses_correct_authoritative_allocations(mock_evaluator):
    mock_evaluator["response"] = make_response([
        criterion("Correctly expand FIFO", 3, 3),
        criterion("Explain older stock first", 4, 4),
        criterion("Explain how it reduces food waste", 0, 3)
    ], 7)

    result = evaluator.evaluate_answer(
        question="What is FIFO in restaurant inventory management?",
        student_answer=(
            "FIFO means First In, First Out. "
            "Older food stock should be used before newer stock."
        ),
        rubric=FIFO_RUBRIC,
        max_score=10
    )

    assert result["score"] == 7
    assert result["max_score"] == 10
    assert [item["awarded_marks"] for item in result["criterion_scores"]] == [3, 4, 0]
    assert [item["max_marks"] for item in result["criterion_scores"]] == [3, 4, 3]
    assert result["scoring_validation"]["valid"] is True
    assert result["rubric_validation"]["mode"] == "explicit"


def test_ai_cannot_change_authoritative_maximum_marks(mock_evaluator):
    mock_evaluator["response"] = make_response([
        criterion("Correctly expand FIFO", 3, 3),
        criterion("Explain older stock first", 4, 4),
        criterion("Explain how it reduces food waste", 3, 4)
    ], 10)

    result = evaluator.evaluate_answer(
        question="Explain FIFO.",
        student_answer="FIFO means First In, First Out.",
        rubric=FIFO_RUBRIC,
        max_score=10
    )

    assert result["criterion_scores"][2]["max_marks"] == 3
    assert result["scoring_validation"]["model_maximums_consistent"] is False
    assert result["scoring_validation"]["valid"] is False


def test_missing_criterion_requires_manual_review(mock_evaluator):
    mock_evaluator["response"] = make_response([
        criterion("Correctly expand FIFO", 3, 3),
        criterion("Explain older stock first", 4, 4)
    ], 7)

    result = evaluator.evaluate_answer(
        question="Explain FIFO.",
        student_answer="FIFO means First In, First Out.",
        rubric=FIFO_RUBRIC,
        max_score=10
    )

    assert len(result["criterion_scores"]) == 3
    assert result["criterion_scores"][2]["awarded_marks"] == 0
    assert result["scoring_validation"]["criterion_structure_valid"] is False
    assert result["scoring_validation"]["valid"] is False


def test_duplicate_criterion_requires_manual_review(mock_evaluator):
    mock_evaluator["response"] = make_response([
        criterion("Correctly expand FIFO", 3, 3),
        criterion("Correctly expand FIFO", 3, 3),
        criterion("Explain older stock first", 4, 4)
    ], 10)

    result = evaluator.evaluate_answer(
        question="Explain FIFO.",
        student_answer="FIFO means First In, First Out.",
        rubric=FIFO_RUBRIC,
        max_score=10
    )

    assert result["scoring_validation"]["criterion_structure_valid"] is False
    assert result["scoring_validation"]["valid"] is False


def test_free_text_rubric_uses_one_holistic_criterion(mock_evaluator):
    mock_evaluator["response"] = make_response([
        criterion("Overall rubric compliance", 6, 10)
    ], 6)

    result = evaluator.evaluate_answer(
        question="Explain restaurant inventory control.",
        student_answer="Inventory control tracks stock levels.",
        rubric=(
            "Evaluate understanding of demand forecasting, purchasing, "
            "receiving stock, storage practices and stock control."
        ),
        max_score=10
    )

    assert result["rubric_validation"]["status"] == "unstructured"
    assert result["rubric_validation"]["mode"] == "holistic"
    assert len(result["criterion_scores"]) == 1
    assert result["criterion_scores"][0]["max_marks"] == 10
    assert result["scoring_validation"]["valid"] is True


def test_invalid_rubric_does_not_call_ai(monkeypatch):
    class FakeLLM:
        def invoke(self, prompt):
            pytest.fail("AI should not run for an invalid rubric.")

    monkeypatch.setattr(evaluator, "llm", FakeLLM())
    monkeypatch.setattr(
        evaluator,
        "retrieve_relevant_context",
        lambda *args, **kwargs: []
    )

    result = evaluator.evaluate_answer(
        question="Explain FIFO.",
        student_answer="FIFO means First In, First Out.",
        rubric=(
            "- Correct definition: 3 marks.\n"
            "- Explain rotation: 4 marks."
        ),
        max_score=10
    )

    assert result["rubric_validation"]["status"] == "invalid"
    assert result["scoring_validation"]["valid"] is False
    assert result["criterion_scores"] == []
    assert result["score"] is None
    assert result["evaluation_status"] == "manual_review_required"
    assert result["scoring_validation"]["calculated_score"] is None
    assert result["scoring_validation"]["calculated_max_score"] is None


def test_over_awarded_criterion_requires_manual_review(mock_evaluator):
    mock_evaluator["response"] = make_response([
        criterion("Correctly expand FIFO", 4, 3),
        criterion("Explain older stock first", 4, 4),
        criterion("Explain how it reduces food waste", 3, 3)
    ], 11)

    result = evaluator.evaluate_answer(
        question="Explain FIFO.",
        student_answer="FIFO means First In, First Out.",
        rubric=FIFO_RUBRIC,
        max_score=10
    )

    assert result["scoring_validation"]["criteria_with_invalid_marks"] is True
    assert result["scoring_validation"]["valid"] is False



def test_model_reported_score_is_preserved_when_inconsistent(mock_evaluator):
    mock_evaluator["response"] = make_response([
        criterion("Correctly expand FIFO", 3, 3),
        criterion("Explain older stock first", 4, 4),
        criterion("Explain how it reduces food waste", 0, 3)
    ], 8)

    result = evaluator.evaluate_answer(
        question="What is FIFO in restaurant inventory management?",
        student_answer=(
            "FIFO means First In, First Out. "
            "Older food stock should be used before newer stock."
        ),
        rubric=FIFO_RUBRIC,
        max_score=10
    )

    assert result["score"] == 7
    assert result["scoring_validation"]["model_reported_score"] == 8
    assert result["scoring_validation"]["calculated_score"] == 7
    assert result["scoring_validation"]["score_consistent"] is False
    assert result["scoring_validation"]["valid"] is False

def test_malformed_model_response_is_handled_safely(mock_evaluator):
    mock_evaluator["response"] = json.dumps({
        "score": 10,
        "criterion_scores": [],
        "strengths": [],
        "missing_concepts": [],
        "feedback": "Incomplete response."
    })

    report = evaluator.evaluate_answer(
        question="Explain FIFO.",
        student_answer="FIFO means First In, First Out.",
        rubric=FIFO_RUBRIC,
        max_score=10
    )

    assert report["score"] is None
    assert report["evaluation_status"] == "manual_review_required"
    assert report["criterion_scores"] == []
    assert report["scoring_validation"]["valid"] is False
    assert "No AI score has been assigned" in report["feedback"]


def test_invalid_model_json_is_rejected(mock_evaluator):
    mock_evaluator["response"] = "{invalid json"

    report = evaluator.evaluate_answer(
        question="Explain FIFO.",
        student_answer="FIFO means First In, First Out.",
        rubric=FIFO_RUBRIC,
        max_score=10
    )

    assert report["score"] is None
    assert report["evaluation_status"] == "manual_review_required"
    assert report["criterion_scores"] == []
    assert report["scoring_validation"]["valid"] is False

@pytest.mark.parametrize(
    "field,value",
    [
        ("awarded_marks", float("nan")),
        ("awarded_marks", float("inf")),
        ("awarded_marks", float("-inf")),
        ("max_marks", float("nan")),
        ("max_marks", float("inf")),
        ("max_marks", float("-inf")),
    ],
)
def test_criterion_score_rejects_non_finite_values(field, value):
    data = {
        "criterion": "Correctness",
        "awarded_marks": 1.0,
        "max_marks": 5.0,
        "explanation": "Test"
    }
    data[field] = value

    with pytest.raises(ValidationError):
        evaluator.CriterionScore.model_validate(data)


@pytest.mark.parametrize(
    "value",
    [float("nan"), float("inf"), float("-inf")],
)
def test_evaluation_result_rejects_non_finite_score(value):
    data = {
        "score": value,
        "criterion_scores": [
            {
                "criterion": "Correctness",
                "awarded_marks": 1.0,
                "max_marks": 5.0,
                "explanation": "Test"
            }
        ],
        "strengths": [],
        "missing_concepts": [],
        "feedback": "Test",
        "improvement_suggestion": "Test"
    }

    with pytest.raises(ValidationError):
        evaluator.EvaluationResult.model_validate(data)


def test_evaluation_result_accepts_finite_scores():
    result = evaluator.EvaluationResult.model_validate({
        "score": 4.0,
        "criterion_scores": [
            {
                "criterion": "Correctness",
                "awarded_marks": 4.0,
                "max_marks": 5.0,
                "explanation": "Valid score"
            }
        ],
        "strengths": [],
        "missing_concepts": [],
        "feedback": "Good",
        "improvement_suggestion": "Continue"
    })

    assert result.score == 4.0