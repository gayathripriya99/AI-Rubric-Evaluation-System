from types import SimpleNamespace
from unittest.mock import MagicMock

from analytics_routes import get_analytics_summary


class RowsResult:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


def test_assessment_average_uses_completed_submissions_only():
    db = MagicMock()

    db.execute.side_effect = [
        RowsResult([
            ("student", 2),
            ("reviewer", 1),
        ]),
        RowsResult([
            ("completed", 1),
            ("manual_review", 1),
            ("failed", 1),
        ]),
        RowsResult([
            (7, "Python Assessment", True, 3, 80.0),
        ]),
        RowsResult([
            (4, "Reviewer", "reviewer@example.com", 2, 1),
        ]),
    ]

    db.scalar.side_effect = [2, 1, 80.0]

    response = get_analytics_summary(
        current_admin=SimpleNamespace(id=1, role="admin"),
        db=db,
    )

    assessment = response["assessment_performance"][0]

    assert assessment["total_submissions"] == 3
    assert assessment["average_score_percentage"] == 80.0

    overview = response["overview"]
    assert overview["total_users"] == 3
    assert overview["total_students"] == 2
    assert overview["total_reviewers"] == 1
    assert overview["total_submissions"] == 3
    assert overview["completed_submissions"] == 1
    assert overview["pending_submissions"] == 2
    assert overview["average_score_percentage"] == 80.0

    reviewer = response["reviewer_workload"][0]
    assert reviewer["total_assignments"] == 2
    assert reviewer["completed_assignments"] == 1
    assert reviewer["pending_assignments"] == 1

    assessment_statement = db.execute.call_args_list[2].args[0]
    compiled = assessment_statement.compile()

    assert "submissions.status" in str(compiled)
    assert "completed" in compiled.params.values()



def test_empty_analytics_data_returns_safe_defaults():
    db = MagicMock()
    db.execute.side_effect = [
        RowsResult([]),
        RowsResult([]),
        RowsResult([]),
        RowsResult([]),
    ]
    db.scalar.side_effect = [0, 0, None]

    response = get_analytics_summary(
        current_admin=SimpleNamespace(id=1, role="admin"),
        db=db,
    )

    assert response["status"] == "success"
    assert response["overview"]["total_users"] == 0
    assert response["overview"]["total_assessments"] == 0
    assert response["overview"]["active_assessments"] == 0
    assert response["overview"]["total_submissions"] == 0
    assert response["overview"]["completed_submissions"] == 0
    assert response["overview"]["pending_submissions"] == 0
    assert response["overview"]["average_score_percentage"] is None
    assert response["assessment_performance"] == []
    assert response["reviewer_workload"] == []
    assert response["users_by_role"] == {}
    assert response["submissions_by_status"] == {}
