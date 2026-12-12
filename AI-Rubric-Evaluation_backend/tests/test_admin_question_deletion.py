from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from admin_routes import delete_assessment_question


def test_delete_unused_question_successfully():
    question = SimpleNamespace(id=10, assessment_id=2)
    db = MagicMock()
    db.scalar.side_effect = [question, None]

    result = delete_assessment_question(
        assessment_id=2,
        question_id=10,
        current_admin=SimpleNamespace(role="admin"),
        db=db,
    )

    assert result["status"] == "success"
    assert result["message"] == "Question deleted successfully."
    db.delete.assert_called_once_with(question)
    db.commit.assert_called_once()


def test_delete_question_returns_404_when_not_found():
    db = MagicMock()
    db.scalar.return_value = None

    with pytest.raises(HTTPException) as error:
        delete_assessment_question(
            assessment_id=2,
            question_id=999,
            current_admin=SimpleNamespace(role="admin"),
            db=db,
        )

    assert error.value.status_code == 404
    db.delete.assert_not_called()
    db.commit.assert_not_called()


def test_delete_question_returns_409_when_student_answer_exists():
    question = SimpleNamespace(id=10, assessment_id=2)
    db = MagicMock()
    db.scalar.side_effect = [question, 501]

    with pytest.raises(HTTPException) as error:
        delete_assessment_question(
            assessment_id=2,
            question_id=10,
            current_admin=SimpleNamespace(role="admin"),
            db=db,
        )

    assert error.value.status_code == 409
    assert "student submissions" in error.value.detail
    db.delete.assert_not_called()
    db.commit.assert_not_called()
