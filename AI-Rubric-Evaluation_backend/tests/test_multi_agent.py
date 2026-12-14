import json
from types import SimpleNamespace

import pytest

from rag import multi_agent


@pytest.fixture
def evaluation_report():
    return {
        "score": 8.0,
        "max_score": 10.0,
        "criterion_scores": [
            {
                "criterion": "Correct definition",
                "awarded_marks": 3.0,
                "max_marks": 3.0,
                "explanation": "Definition is correct."
            },
            {
                "criterion": "Explain older stock first",
                "awarded_marks": 3.0,
                "max_marks": 4.0,
                "explanation": "Main concept is explained."
            },
            {
                "criterion": "Explain waste reduction",
                "awarded_marks": 2.0,
                "max_marks": 3.0,
                "explanation": "Partial explanation is present."
            }
        ],
        "rubric_validation": {
            "status": "valid",
            "mode": "explicit",
            "criteria": [
                {
                    "criterion": "Correct definition",
                    "max_marks": 3.0
                },
                {
                    "criterion": "Explain older stock first",
                    "max_marks": 4.0
                },
                {
                    "criterion": "Explain waste reduction",
                    "max_marks": 3.0
                }
            ],
            "total_marks": 10.0,
            "message": "Explicit criterion allocations are valid."
        },
        "scoring_validation": {
            "valid": True,
            "score_consistent": True,
            "maximum_consistent": True,
            "criteria_with_invalid_marks": False,
            "calculated_score": 8.0,
            "calculated_max_score": 10.0
        },
        "strengths": ["Correct explanation"],
        "missing_concepts": [],
        "feedback": "Good answer.",
        "improvement_suggestion": "Add another example.",
        "retrieved_context": []
    }


def run_workflow(monkeypatch, evaluation_report, verifier_response):
    monkeypatch.setattr(
        multi_agent,
        "evaluate_answer",
        lambda **kwargs: evaluation_report
    )

    class FakeVerifier:
        def invoke(self, prompt):
            return SimpleNamespace(content=verifier_response)

    monkeypatch.setattr(
        multi_agent,
        "create_chat_model",
        lambda **kwargs: FakeVerifier()
    )

    return multi_agent.evaluation_graph.invoke({
        "question": "Explain FIFO.",
        "student_answer": "FIFO means First In, First Out.",
        "rubric": (
            "- Correct definition: 3 marks.\n"
            "- Explain older stock first: 4 marks.\n"
            "- Explain waste reduction: 3 marks."
        ),
        "max_score": 10.0
    })


def valid_verifier_response():
    return json.dumps({
        "valid": True,
        "issues": [],
        "recommendation": "Evaluation is consistent."
    })


def test_valid_evaluation_is_verified(monkeypatch, evaluation_report):
    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["status"] == "verified"
    assert result["verification"]["valid"] is True


def test_invalid_verification_requires_manual_review(
    monkeypatch,
    evaluation_report
):
    response = json.dumps({
        "valid": False,
        "issues": ["Feedback does not match the answer."],
        "recommendation": "Reviewer should inspect the result."
    })

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        response
    )

    assert result["status"] == "manual_review_required"


def test_invalid_json_requires_manual_review(
    monkeypatch,
    evaluation_report
):
    result = run_workflow(
        monkeypatch,
        evaluation_report,
        "This is not valid JSON"
    )

    assert result["status"] == "manual_review_required"


@pytest.mark.parametrize("response", ["null", "[]", "123", '"invalid"'])
def test_non_object_json_requires_manual_review(
    monkeypatch,
    evaluation_report,
    response
):
    result = run_workflow(
        monkeypatch,
        evaluation_report,
        response
    )

    assert result["status"] == "manual_review_required"


@pytest.mark.parametrize("score", [-1, 11, True])
def test_invalid_score_requires_manual_review(
    monkeypatch,
    evaluation_report,
    score
):
    evaluation_report["score"] = score

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["status"] == "manual_review_required"


def test_verifier_issues_cannot_be_accepted(
    monkeypatch,
    evaluation_report
):
    response = json.dumps({
        "valid": True,
        "issues": ["A discrepancy was detected."],
        "recommendation": "Review the discrepancy."
    })

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        response
    )

    assert result["status"] == "manual_review_required"


def test_missing_criterion_breakdown_requires_manual_review(
    monkeypatch,
    evaluation_report
):
    evaluation_report.pop("criterion_scores")

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["status"] == "manual_review_required"


def test_missing_scoring_validation_requires_manual_review(
    monkeypatch,
    evaluation_report
):
    evaluation_report.pop("scoring_validation")

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["status"] == "manual_review_required"


def test_score_mismatch_requires_manual_review(
    monkeypatch,
    evaluation_report
):
    evaluation_report["score"] = 9.0

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["status"] == "manual_review_required"


def test_criterion_maximum_mismatch_requires_manual_review(
    monkeypatch,
    evaluation_report
):
    evaluation_report["criterion_scores"][0]["max_marks"] = 2.0

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["status"] == "manual_review_required"


def test_over_awarded_criterion_requires_manual_review(
    monkeypatch,
    evaluation_report
):
    evaluation_report["criterion_scores"][0]["awarded_marks"] = 4.0

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["status"] == "manual_review_required"


def test_invalid_scoring_validation_requires_manual_review(
    monkeypatch,
    evaluation_report
):
    evaluation_report["scoring_validation"]["valid"] = False

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["status"] == "manual_review_required"


def test_boolean_criterion_marks_require_manual_review(
    monkeypatch,
    evaluation_report
):
    evaluation_report["criterion_scores"][0]["awarded_marks"] = True

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["status"] == "manual_review_required"


# Rubric structure validation tests

def test_missing_rubric_validation_requires_manual_review(
    monkeypatch, evaluation_report
):
    evaluation_report.pop("rubric_validation")

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["verification"]["valid"] is False


def test_invalid_rubric_status_requires_manual_review(
    monkeypatch, evaluation_report
):
    evaluation_report["rubric_validation"]["status"] = "invalid"

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["verification"]["valid"] is False


def test_rubric_mode_mismatch_requires_manual_review(
    monkeypatch, evaluation_report
):
    evaluation_report["rubric_validation"]["mode"] = "holistic"

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["verification"]["valid"] is False


def test_explicit_criterion_mismatch_requires_manual_review(
    monkeypatch, evaluation_report
):
    evaluation_report["rubric_validation"]["criteria"][0][
        "criterion"
    ] = "Different criterion"

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["verification"]["valid"] is False


def test_valid_holistic_rubric_is_accepted(monkeypatch, evaluation_report):
    evaluation_report["criterion_scores"] = [
        {
            "criterion": "Overall rubric compliance",
            "awarded_marks": 8.0,
            "max_marks": 10.0,
            "explanation": "The answer substantially follows the rubric."
        }
    ]

    evaluation_report["rubric_validation"] = {
        "status": "unstructured",
        "mode": "holistic",
        "criteria": [],
        "total_marks": None,
        "message": "No explicit criterion mark allocations found."
    }

    result = run_workflow(
        monkeypatch,
        evaluation_report,
        valid_verifier_response()
    )

    assert result["verification"]["valid"] is True
    assert result["status"] == "verified"



def test_evaluator_fallback_skips_verifier_model(
    monkeypatch, evaluation_report
):
    evaluation_report["evaluation_status"] = "manual_review_required"
    evaluation_report["score"] = None

    monkeypatch.setattr(
        multi_agent,
        "evaluate_answer",
        lambda **kwargs: evaluation_report
    )

    def fail_if_verifier_created(**kwargs):
        raise AssertionError(
            "Verifier model must not be created when evaluator requires manual review."
        )

    monkeypatch.setattr(
    multi_agent,
    "create_chat_model",
    fail_if_verifier_created
    )

    result = multi_agent.evaluation_graph.invoke({
        "question": "Explain FIFO.",
        "student_answer": "FIFO means First In, First Out.",
        "rubric": (
            "- Correct definition: 3 marks.\n"
            "- Explain older stock first: 4 marks.\n"
            "- Explain waste reduction: 3 marks."
        ),
        "max_score": 10.0
    })

    assert result["status"] == "manual_review_required"
    assert result["verification"]["valid"] is False
    assert "No AI score was assigned." in (
        result["verification"]["recommendation"]
    )


@pytest.mark.parametrize("malformed_report", [None, [], "invalid"])
def test_malformed_evaluator_report_skips_verifier_model(
    monkeypatch, malformed_report
):
    monkeypatch.setattr(
        multi_agent,
        "evaluate_answer",
        lambda **kwargs: malformed_report
    )

    def fail_if_verifier_created(**kwargs):
        raise AssertionError(
        "Verifier model must not be created for malformed evaluator reports."
    )

    monkeypatch.setattr(
        multi_agent,
        "create_chat_model",
        fail_if_verifier_created
    )

    result = multi_agent.evaluation_graph.invoke({
        "question": "Explain FIFO.",
        "student_answer": "FIFO means First In, First Out.",
        "rubric": (
            "- Correct definition: 3 marks.\n"
            "- Explain older stock first: 4 marks.\n"
            "- Explain waste reduction: 3 marks."
        ),
        "max_score": 10.0
    })

    assert result["status"] == "manual_review_required"
    assert result["verification"]["valid"] is False
    assert (
        "AI evaluator returned an invalid evaluation report."
        in result["verification"]["issues"]
    )
    assert "No AI score was assigned." in (
        result["verification"]["recommendation"]
    )

def test_verifier_model_exception_requires_manual_review(
    monkeypatch, evaluation_report
):
    monkeypatch.setattr(
        multi_agent,
        "evaluate_answer",
        lambda **kwargs: evaluation_report
    )

    class FailingVerifier:
        def invoke(self, prompt):
            raise RuntimeError("Simulated AI provider connection failure.")

    monkeypatch.setattr(
        multi_agent,
        "create_chat_model",
        lambda **kwargs: FailingVerifier()
    )

    result = multi_agent.evaluation_graph.invoke({
        "question": "Explain FIFO.",
        "student_answer": "FIFO means First In, First Out.",
        "rubric": (
            "- Correct definition: 3 marks.\n"
            "- Explain older stock first: 4 marks.\n"
            "- Explain waste reduction: 3 marks."
        ),
        "max_score": 10.0
    })

    assert result["status"] == "manual_review_required"
    assert result["verification"]["valid"] is False
