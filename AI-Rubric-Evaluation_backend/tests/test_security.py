from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from security import require_role


def test_admin_role_is_allowed():
    admin = SimpleNamespace(role="admin")
    checker = require_role("admin")

    assert checker(current_user=admin) is admin


def test_student_cannot_access_admin_resources():
    student = SimpleNamespace(role="student")
    checker = require_role("admin")

    with pytest.raises(HTTPException) as error:
        checker(current_user=student)

    assert error.value.status_code == 403


def test_reviewer_cannot_access_admin_resources():
    reviewer = SimpleNamespace(role="reviewer")
    checker = require_role("admin")

    with pytest.raises(HTTPException) as error:
        checker(current_user=reviewer)

    assert error.value.status_code == 403

from unittest.mock import MagicMock, patch

from security import get_current_user


def test_missing_token_is_rejected():
    with pytest.raises(HTTPException) as error:
        get_current_user(credentials=None, db=MagicMock())

    assert error.value.status_code == 401


def test_invalid_token_is_rejected():
    credentials = SimpleNamespace(credentials="invalid-token")

    with patch("security.decode_access_token", side_effect=Exception("Invalid token")):
        with pytest.raises(HTTPException) as error:
            get_current_user(credentials=credentials, db=MagicMock())

    assert error.value.status_code == 401


def test_nonexistent_user_is_rejected():
    credentials = SimpleNamespace(credentials="valid-looking-token")
    db = MagicMock()
    db.execute.return_value.scalar_one_or_none.return_value = None

    with patch(
        "security.decode_access_token",
        return_value={"sub": "999999"}
    ):
        with pytest.raises(HTTPException) as error:
            get_current_user(credentials=credentials, db=db)

    assert error.value.status_code == 401

def test_deactivated_user_is_rejected():
    credentials = SimpleNamespace(credentials="valid-token")
    inactive_user = SimpleNamespace(id=10, is_active=False)

    db = MagicMock()
    db.execute.return_value.scalar_one_or_none.return_value = inactive_user

    with patch(
        "security.decode_access_token",
        return_value={"sub": "10"}
    ):
        with pytest.raises(HTTPException) as error:
            get_current_user(credentials=credentials, db=db)

    assert error.value.status_code == 403

from unittest.mock import patch

from submission_routes import get_submission_detail


def test_student_cannot_access_another_students_submission():
    student = SimpleNamespace(id=10, role="student")

    db = MagicMock()
    db.execute.return_value.one_or_none.return_value = None

    with pytest.raises(HTTPException) as error:
        get_submission_detail(
            submission_id=999,
            current_user=student,
            db=db,
        )

    assert error.value.status_code == 404


def test_student_submission_detail_checks_ownership():
    student = SimpleNamespace(id=10, role="student")

    db = MagicMock()
    db.execute.return_value.one_or_none.return_value = None

    with pytest.raises(HTTPException):
        get_submission_detail(
            submission_id=25,
            current_user=student,
            db=db,
        )

    executed_query = db.execute.call_args.args[0]
    compiled_query = str(executed_query)

    assert "submissions.user_id" in compiled_query
    assert "submissions.id" in compiled_query
