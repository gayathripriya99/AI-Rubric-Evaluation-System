from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from admin_routes import (
    RoleUpdateRequest,
    update_user_role,
    update_user_status,
)


def make_admin(user_id=2, is_active=True):
    return SimpleNamespace(
        id=user_id,
        full_name="Target Admin",
        email="target@example.com",
        role="admin",
        is_active=is_active,
    )


def test_cannot_demote_last_active_admin():
    target = make_admin()
    db = MagicMock()
    db.get.return_value = target
    db.scalars.return_value.all.return_value = [2]

    with pytest.raises(HTTPException) as error:
        update_user_role(
            user_id=2,
            request=RoleUpdateRequest(role="reviewer"),
            current_admin=SimpleNamespace(id=1),
            db=db,
        )

    assert error.value.status_code == 409
    assert "last active administrator" in error.value.detail.lower()
    db.commit.assert_not_called()


def test_can_demote_admin_when_another_active_admin_exists():
    target = make_admin()
    db = MagicMock()
    db.get.return_value = target
    db.scalars.return_value.all.return_value = [1, 2]
    db.refresh.side_effect = lambda user: None

    response = update_user_role(
        user_id=2,
        request=RoleUpdateRequest(role="reviewer"),
        current_admin=SimpleNamespace(id=1),
        db=db,
    )

    assert response["status"] == "success"
    assert target.role == "reviewer"
    db.commit.assert_called_once()


def test_cannot_deactivate_last_active_admin():
    target = make_admin()
    db = MagicMock()
    db.get.return_value = target
    db.scalars.return_value.all.return_value = [2]

    with pytest.raises(HTTPException) as error:
        update_user_status(
            user_id=2,
            is_active=False,
            current_admin=SimpleNamespace(id=1),
            db=db,
        )

    assert error.value.status_code == 409
    assert "last active administrator" in error.value.detail.lower()
    db.commit.assert_not_called()


def test_can_deactivate_admin_when_another_active_admin_exists():
    target = make_admin()
    db = MagicMock()
    db.get.return_value = target
    db.scalars.return_value.all.return_value = [1, 2]
    db.refresh.side_effect = lambda user: None

    response = update_user_status(
        user_id=2,
        is_active=False,
        current_admin=SimpleNamespace(id=1),
        db=db,
    )

    assert response["status"] == "success"
    assert target.is_active is False
    db.commit.assert_called_once()


def test_inactive_admin_demotion_does_not_require_active_admin_check():
    target = make_admin(is_active=False)
    db = MagicMock()
    db.get.return_value = target
    db.refresh.side_effect = lambda user: None

    response = update_user_role(
        user_id=2,
        request=RoleUpdateRequest(role="reviewer"),
        current_admin=SimpleNamespace(id=1),
        db=db,
    )

    assert response["status"] == "success"
    assert target.role == "reviewer"
    db.scalars.assert_not_called()
    db.commit.assert_called_once()
