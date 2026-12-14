from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

import submission_routes
from models import EvaluationResult, Submission
from submission_routes import SubmissionRequest, create_submission


class ScalarResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def scalar_one(self):
        return self.value


class QuestionsResult:
    def __init__(self, values):
        self.values = values

    def scalars(self):
        return self

    def all(self):
        return self.values


def make_question(question_id, order):
    return SimpleNamespace(
        id=question_id,
        display_order=order,
        question_text=f"Question {order}",
        rubric="Award marks for a correct answer.",
        max_marks=Decimal("10.00"),
    )


def verified_result(score):
    return {
        "status": "verified",
        "evaluation": {
            "score": score,
            "strengths": ["Correct explanation"],
            "missing_concepts": [],
            "feedback": "Good answer.",
            "improvement_suggestion": "",
        },
        "verification": {
            "valid": True,
            "issues": [],
        },
    }


def manual_review_result(score):
    result = verified_result(score)
    result["status"] = "manual_review_required"
    result["verification"] = {
        "valid": False,
        "issues": ["Scoring needs human review."],
    }
    return result


def run_submission(monkeypatch, questions, ai_results):
    assessment = SimpleNamespace(
        id=3,
        is_active=True,
        max_score=Decimal(str(len(questions) * 10)),
    )

    answers = [
        SimpleNamespace(
            id=100 + question.id,
            answer_text=f"Answer {question.id}",
        )
        for question in questions
    ]

    db = MagicMock()
    created_objects = []

    db.add.side_effect = created_objects.append

    def flush():
        created_objects[0].id = 900

    db.flush.side_effect = flush

    def refresh(instance):
        if instance.submitted_at is None:
            instance.submitted_at = datetime.now(timezone.utc)

    db.refresh.side_effect = refresh
    db.get.side_effect = lambda model, record_id: created_objects[0]

    db.execute.side_effect = [
        ScalarResult(assessment),
        QuestionsResult(questions),
        *[ScalarResult(answer) for answer in answers],
    ]

    graph = MagicMock()
    graph.invoke.side_effect = ai_results
    monkeypatch.setattr(submission_routes, "evaluation_graph", graph)

    response = create_submission(
        request=SubmissionRequest(
            assessment_id=3,
            answers={
                question.id: f"Answer {question.id}"
                for question in questions
            },
        ),
        current_user=SimpleNamespace(id=7),
        db=db,
    )

    return response, created_objects, db


def test_all_verified_scores_are_aggregated(monkeypatch):
    questions = [make_question(1, 1), make_question(2, 2)]

    response, created, db = run_submission(
        monkeypatch,
        questions,
        [verified_result(8), verified_result(9)],
    )

    submission = next(obj for obj in created if isinstance(obj, Submission))
    evaluations = [
        obj for obj in created if isinstance(obj, EvaluationResult)
    ]

    assert response["evaluation_status"] == "completed"
    assert response["total_score"] == 17.0
    assert submission.total_score == Decimal("17.00")
    assert len(evaluations) == 2
    assert all(
        item.evaluation_status == "verified"
        for item in evaluations
    )
    db.commit.assert_called()


def test_unverified_score_is_not_in_final_aggregate(monkeypatch):
    questions = [make_question(1, 1), make_question(2, 2)]

    response, created, db = run_submission(
        monkeypatch,
        questions,
        [verified_result(8), manual_review_result(9)],
    )

    submission = next(obj for obj in created if isinstance(obj, Submission))
    evaluations = [
        obj for obj in created if isinstance(obj, EvaluationResult)
    ]

    assert response["evaluation_status"] == "manual_review"
    assert response["total_score"] is None
    assert submission.total_score is None
    assert len(evaluations) == 2
    assert evaluations[0].score == Decimal("8")
    assert evaluations[1].score == Decimal("9")
    assert response["question_results"][1]["score"] is None
    assert response["question_results"][1]["evaluation_status"] == (
        "manual_review_required"
    )
    db.commit.assert_called()


def test_ai_exception_withholds_final_aggregate(monkeypatch):
    questions = [make_question(1, 1), make_question(2, 2)]

    response, created, db = run_submission(
        monkeypatch,
        questions,
        [
            verified_result(8),
            RuntimeError("AI service unavailable"),
        ],
    )

    submission = next(obj for obj in created if isinstance(obj, Submission))
    evaluations = [
        obj for obj in created if isinstance(obj, EvaluationResult)
    ]

    assert response["evaluation_status"] == "manual_review"
    assert response["total_score"] is None
    assert submission.total_score is None
    assert len(evaluations) == 1
    assert response["failed_questions"][0]["question_id"] == 2
    assert response["completed_questions"] == 1
    db.commit.assert_called()


def test_manual_review_report_without_score_preserves_submission(monkeypatch):
    questions = [make_question(1, 1), make_question(2, 2)]

    failed_ai_result = {
        "status": "manual_review_required",
        "evaluation": {
            "score": None,
            "evaluation_status": "manual_review_required",
            "feedback": "Automatic evaluation could not be completed.",
        },
        "verification": {
            "valid": False,
            "issues": ["AI response could not be validated."],
        },
    }

    response, created, db = run_submission(
        monkeypatch,
        questions,
        [verified_result(8), failed_ai_result],
    )

    submission = next(
        obj for obj in created if isinstance(obj, Submission)
    )
    evaluations = [
        obj for obj in created if isinstance(obj, EvaluationResult)
    ]

    assert response["evaluation_status"] == "manual_review"
    assert response["total_score"] is None
    assert submission.total_score is None
    assert len(evaluations) == 1
    assert evaluations[0].score == Decimal("8")
    assert response["failed_questions"][0]["question_id"] == 2
    assert response["completed_questions"] == 1
    db.commit.assert_called()
