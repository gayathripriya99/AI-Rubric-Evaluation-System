from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from admin_routes import commit_admin_transaction


def test_admin_transaction_commits_successfully():
    db = MagicMock()
    commit_admin_transaction(db)
    db.commit.assert_called_once()
    db.rollback.assert_not_called()


def test_admin_transaction_rolls_back_on_integrity_error():
    db = MagicMock()
    db.commit.side_effect = IntegrityError(
        "statement", {}, Exception("database detail")
    )

    with pytest.raises(HTTPException) as error:
        commit_admin_transaction(db)

    assert error.value.status_code == 409
    assert error.value.detail == (
        "The requested change conflicts with existing data."
    )
    db.rollback.assert_called_once()


def test_admin_transaction_rolls_back_on_database_error():
    db = MagicMock()
    db.commit.side_effect = SQLAlchemyError("database detail")

    with pytest.raises(HTTPException) as error:
        commit_admin_transaction(db)

    assert error.value.status_code == 500
    assert error.value.detail == (
        "Unable to save admin changes. Please try again."
    )
    db.rollback.assert_called_once()
