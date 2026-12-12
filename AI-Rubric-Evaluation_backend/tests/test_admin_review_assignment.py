import pytest
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi import HTTPException

from admin_routes import list_unassigned_submissions
from reviewer_routes import (
    ReviewerAssignmentRequest,
    assign_submission,
)


class ScalarResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value


@pytest.mark.parametrize(
    "status",
    ["failed", "manual_review", "completed"],
)
def test_admin_can_assign_reviewable_submission(status):
    submission = SimpleNamespace(id=55, status=status)
    reviewer = SimpleNamespace(id=4)

    db = MagicMock()
    db.get.return_value = submission
    db.execute.side_effect = [
        ScalarResult(reviewer),
        ScalarResult(None),
    ]
    db.refresh.side_effect = lambda item: setattr(item, "id", 77)

    response = assign_submission(
        request=ReviewerAssignmentRequest(
            submission_id=55,
            reviewer_id=4,
        ),
        current_admin=SimpleNamespace(id=1),
        db=db,
    )

    assignment = db.add.call_args.args[0]

    assert response["status"] == "success"
    assert response["assignment"]["submission_id"] == 55
    assert response["assignment"]["reviewer_id"] == 4
    assert assignment.status == "assigned"
    db.commit.assert_called_once()


@pytest.mark.parametrize("status", ["pending", "processing"])
def test_admin_cannot_assign_incomplete_submission(status):
    submission = SimpleNamespace(id=55, status=status)

    db = MagicMock()
    db.get.return_value = submission

    with pytest.raises(HTTPException) as error:
        assign_submission(
            request=ReviewerAssignmentRequest(
                submission_id=55,
                reviewer_id=4,
            ),
            current_admin=SimpleNamespace(id=1),
            db=db,
        )

    assert error.value.status_code == 409
    assert "can be assigned" in error.value.detail
    db.execute.assert_not_called()
    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_admin_unassigned_queue_includes_all_reviewable_statuses():
    db = MagicMock()
    db.execute.return_value.all.return_value = []

    response = list_unassigned_submissions(
        current_admin=SimpleNamespace(id=1),
        db=db,
    )

    statement = db.execute.call_args.args[0]
    compiled = statement.compile()

    expected_statuses = {
        "completed",
        "manual_review",
        "failed",
    }

    bound_statuses = [
        value
        for value in compiled.params.values()
        if isinstance(value, (list, tuple))
    ]

    assert any(
        set(values) == expected_statuses
        for values in bound_statuses
    )
    assert response["status"] == "success"
    assert response["total"] == 0

def test_admin_cannot_assign_submission_to_inactive_reviewer():
    submission = SimpleNamespace(id=55, status="manual_review")
    inactive_reviewer = SimpleNamespace(id=4, is_active=False)

    db = MagicMock()
    db.get.return_value = submission
    db.execute.return_value = ScalarResult(None)

    with pytest.raises(HTTPException) as error:
        assign_submission(
            request=ReviewerAssignmentRequest(
                submission_id=55,
                reviewer_id=4,
            ),
            current_admin=SimpleNamespace(id=1),
            db=db,
        )
    statement = db.execute.call_args.args[0]
    compiled_sql = str(statement.compile())

    assert "is_active IS true" in compiled_sql
    assert error.value.status_code == 404
    assert "Reviewer not found" in error.value.detail
    db.add.assert_not_called()
    db.commit.assert_not_called()