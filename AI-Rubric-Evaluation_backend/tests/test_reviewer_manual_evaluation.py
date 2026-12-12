import pytest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi import HTTPException

from reviewer_routes import (
    ReviewerEvaluationUpdateRequest,
    update_reviewer_evaluation,
    approve_reviewer_submission,
)


class ScalarResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value


class RowResult:
    def __init__(self, value):
        self.value = value

    def one_or_none(self):
        return self.value


class ListResult:
    def __init__(self, value):
        self.value = value

    def all(self):
        return self.value


def make_db(assignment, answer_record=None, evaluation=None):
    db = MagicMock()
    db.execute.side_effect = [
        ScalarResult(assignment),
        RowResult(answer_record),
        ScalarResult(evaluation),
    ]

    def refresh(instance):
        instance.id = 987

    db.refresh.side_effect = refresh
    return db


def reviewer():
    return SimpleNamespace(id=7)


def assigned_reviewer():
    return SimpleNamespace(status="assigned")


def answer_and_question(max_marks="10.00"):
    answer = SimpleNamespace(id=101)
    question = SimpleNamespace(max_marks=Decimal(max_marks))
    return answer, question


def test_missing_ai_evaluation_creates_human_evaluation():
    answer, question = answer_and_question()
    db = make_db(assigned_reviewer(), (answer, question), None)

    request = ReviewerEvaluationUpdateRequest(
        score=8.5,
        strengths=["Correctly identified the main issue"],
        missing_concepts=["Could explain the control procedure further"],
        feedback="Human review completed.",
        improvement_suggestion="Add one practical example.",
    )

    response = update_reviewer_evaluation(
        submission_id=22,
        answer_id=101,
        request=request,
        current_reviewer=reviewer(),
        db=db,
    )

    created = db.add.call_args.args[0]

    assert response["status"] == "success"
    assert response["evaluation"]["evaluation_id"] == 987
    assert created.answer_id == 101
    assert created.score == Decimal("8.5")
    assert created.max_score == Decimal("10.00")
    assert created.evaluation_status == "manual_review_required"
    assert created.is_approved is False
    assert created.verification["method"] == "human_review"
    assert created.verification["ai_evaluation_failed"] is True
    db.commit.assert_called_once()


def test_missing_ai_evaluation_requires_explicit_score():
    answer, question = answer_and_question()
    db = make_db(assigned_reviewer(), (answer, question), None)

    request = ReviewerEvaluationUpdateRequest(
        feedback="Feedback without a score must not create an evaluation."
    )

    with pytest.raises(HTTPException) as error:
        update_reviewer_evaluation(
            submission_id=22,
            answer_id=101,
            request=request,
            current_reviewer=reviewer(),
            db=db,
        )

    assert error.value.status_code == 422
    assert "score is required" in error.value.detail.lower()
    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_manual_score_cannot_exceed_question_maximum():
    answer, question = answer_and_question("10.00")
    db = make_db(assigned_reviewer(), (answer, question), None)

    request = ReviewerEvaluationUpdateRequest(score=10.5)

    with pytest.raises(HTTPException) as error:
        update_reviewer_evaluation(
            submission_id=22,
            answer_id=101,
            request=request,
            current_reviewer=reviewer(),
            db=db,
        )

    assert error.value.status_code == 422
    assert "maximum score" in error.value.detail.lower()
    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_answer_from_another_submission_is_not_accessible():
    db = make_db(assigned_reviewer(), None, None)
    request = ReviewerEvaluationUpdateRequest(score=5)

    with pytest.raises(HTTPException) as error:
        update_reviewer_evaluation(
            submission_id=22,
            answer_id=101,
            request=request,
            current_reviewer=reviewer(),
            db=db,
        )

    assert error.value.status_code == 404
    assert "answer not found" in error.value.detail.lower()
    db.commit.assert_not_called()


def test_unassigned_reviewer_cannot_edit_submission():
    db = make_db(None)
    request = ReviewerEvaluationUpdateRequest(score=5)

    with pytest.raises(HTTPException) as error:
        update_reviewer_evaluation(
            submission_id=22,
            answer_id=101,
            request=request,
            current_reviewer=reviewer(),
            db=db,
        )

    assert error.value.status_code == 404
    assert "assigned submission not found" in error.value.detail.lower()
    db.execute.assert_called_once()
    db.commit.assert_not_called()




def test_approval_completes_submission_and_records_human_review():
    assignment = assigned_reviewer()

    submission = SimpleNamespace(
        id=22,
        assessment_id=3,
        status="manual_review",
        total_score=None,
        max_score=Decimal("10.00"),
        completed_at=None,
    )

    answer = SimpleNamespace(id=101)

    question = SimpleNamespace(
        id=5,
        assessment_id=3,
        max_marks=Decimal("10.00"),
    )

    evaluation = SimpleNamespace(
        score=Decimal("8.50"),
        max_score=Decimal("10.00"),
        is_approved=False,
        reviewed_by=None,
        reviewed_at=None,
        evaluation_status="manual_review_required",
        verification={"method": "human_review"},
    )

    db = MagicMock()
    db.execute.side_effect = [
        ScalarResult(assignment),
        ListResult([(answer, question, evaluation)]),
    ]
    db.get.return_value = submission

    response = approve_reviewer_submission(
        submission_id=22,
        current_reviewer=reviewer(),
        db=db,
    )

    assert response["status"] == "success"
    assert response["approval"]["total_score"] == 8.5
    assert response["approval"]["max_score"] == 10.0
    assert response["approval"]["assignment_status"] == "completed"
    assert response["approval"]["approved_answers"] == 1

    assert submission.status == "completed"
    assert submission.total_score == Decimal("8.50")
    assert submission.completed_at is not None

    assert assignment.status == "completed"
    assert evaluation.is_approved is True
    assert evaluation.reviewed_by == 7
    assert evaluation.reviewed_at is not None
    assert evaluation.evaluation_status == "human_reviewed"

    db.commit.assert_called_once()




def test_approval_rejects_submission_with_missing_evaluation():
    assignment = assigned_reviewer()

    submission = SimpleNamespace(
        id=22,
        assessment_id=3,
        status="manual_review",
        total_score=None,
        max_score=Decimal("10.00"),
        completed_at=None,
    )

    answer = SimpleNamespace(id=101)

    question = SimpleNamespace(
        id=5,
        assessment_id=3,
        max_marks=Decimal("10.00"),
    )

    db = MagicMock()
    db.execute.side_effect = [
        ScalarResult(assignment),
        ListResult([(answer, question, None)]),
    ]
    db.get.return_value = submission

    with pytest.raises(HTTPException) as error:
        approve_reviewer_submission(
            submission_id=22,
            current_reviewer=reviewer(),
            db=db,
        )

    assert error.value.status_code == 409
    assert error.value.detail["missing_answer_ids"] == [101]

    assert submission.status == "manual_review"
    assert submission.total_score is None
    assert assignment.status == "assigned"

    db.commit.assert_not_called()



def test_editing_ai_evaluation_marks_it_for_human_review():
    answer, question = answer_and_question()

    original_verification = {
        "method": "ai",
        "valid": True,
    }

    evaluation = SimpleNamespace(
        answer_id=101,
        score=Decimal("8.00"),
        max_score=Decimal("10.00"),
        strengths=["Good explanation"],
        missing_concepts=[],
        feedback="AI feedback",
        improvement_suggestion="Add an example",
        verification=original_verification.copy(),
        evaluation_status="verified",
        is_approved=False,
    )

    db = make_db(
        assigned_reviewer(),
        (answer, question),
        evaluation,
    )

    request = ReviewerEvaluationUpdateRequest(score=7.25)

    update_reviewer_evaluation(
        submission_id=22,
        answer_id=101,
        request=request,
        current_reviewer=reviewer(),
        db=db,
    )

    assert evaluation.score == Decimal("7.25")
    assert evaluation.evaluation_status == "manual_review_required"
    assert evaluation.verification["method"] == "human_review"
    assert evaluation.verification["human_modified"] is True
    assert (
        evaluation.verification["original_ai_verification"]
        == original_verification
    )
    assert evaluation.is_approved is False

    db.commit.assert_called_once()




def test_approval_rejects_mismatched_evaluation_maximum():
    assignment = assigned_reviewer()

    submission = SimpleNamespace(
        id=22,
        assessment_id=3,
        status="manual_review",
        total_score=None,
        max_score=Decimal("10.00"),
        completed_at=None,
    )

    answer = SimpleNamespace(id=101)

    question = SimpleNamespace(
        id=5,
        assessment_id=3,
        max_marks=Decimal("10.00"),
    )

    evaluation = SimpleNamespace(
        score=Decimal("8.00"),
        max_score=Decimal("9.00"),
        is_approved=False,
        reviewed_by=None,
        reviewed_at=None,
        evaluation_status="manual_review_required",
        verification={"method": "human_review"},
    )

    db = MagicMock()
    db.execute.side_effect = [
        ScalarResult(assignment),
        ListResult([(answer, question, evaluation)]),
    ]
    db.get.return_value = submission

    with pytest.raises(HTTPException) as error:
        approve_reviewer_submission(
            submission_id=22,
            current_reviewer=reviewer(),
            db=db,
        )

    assert error.value.status_code == 409
    assert "maximum does not match" in error.value.detail.lower()

    assert evaluation.is_approved is False
    assert submission.status == "manual_review"
    assert assignment.status == "assigned"

    db.commit.assert_not_called()


def test_approval_rejects_total_above_submission_maximum():
    assignment = assigned_reviewer()

    submission = SimpleNamespace(
        id=22,
        assessment_id=3,
        status="manual_review",
        total_score=None,
        max_score=Decimal("10.00"),
        completed_at=None,
    )

    answer_one = SimpleNamespace(id=101)
    answer_two = SimpleNamespace(id=102)

    question_one = SimpleNamespace(
        id=5,
        assessment_id=3,
        max_marks=Decimal("6.00"),
    )
    question_two = SimpleNamespace(
        id=6,
        assessment_id=3,
        max_marks=Decimal("6.00"),
    )

    evaluation_one = SimpleNamespace(
        score=Decimal("6.00"),
        max_score=Decimal("6.00"),
        is_approved=False,
        reviewed_by=None,
        reviewed_at=None,
        evaluation_status="manual_review_required",
        verification={"method": "human_review"},
    )
    evaluation_two = SimpleNamespace(
        score=Decimal("6.00"),
        max_score=Decimal("6.00"),
        is_approved=False,
        reviewed_by=None,
        reviewed_at=None,
        evaluation_status="manual_review_required",
        verification={"method": "human_review"},
    )

    db = MagicMock()
    db.execute.side_effect = [
        ScalarResult(assignment),
        ListResult([
            (answer_one, question_one, evaluation_one),
            (answer_two, question_two, evaluation_two),
        ]),
    ]
    db.get.return_value = submission

    with pytest.raises(HTTPException) as error:
        approve_reviewer_submission(
            submission_id=22,
            current_reviewer=reviewer(),
            db=db,
        )

    assert error.value.status_code == 409
    assert "exceeds the submission maximum" in error.value.detail.lower()

    assert evaluation_one.is_approved is False
    assert evaluation_two.is_approved is False
    assert submission.status == "manual_review"
    assert assignment.status == "assigned"

    db.commit.assert_not_called()
