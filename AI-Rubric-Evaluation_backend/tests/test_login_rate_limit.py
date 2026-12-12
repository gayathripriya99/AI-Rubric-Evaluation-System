import pytest
from fastapi import HTTPException

import main


@pytest.fixture(autouse=True)
def reset_login_attempts():
    main._login_attempts.clear()
    yield
    main._login_attempts.clear()


def test_login_allows_five_failed_attempts_but_blocks_sixth():
    client_ip = "192.0.2.10"

    for _ in range(5):
        main.check_login_rate_limit(client_ip)
        main.record_failed_login(client_ip)

    with pytest.raises(HTTPException) as error:
        main.check_login_rate_limit(client_ip)

    assert error.value.status_code == 429


def test_login_attempts_expire_after_rate_limit_window(monkeypatch):
    clock = {"now": 100.0}
    monkeypatch.setattr(main.time, "monotonic", lambda: clock["now"])

    client_ip = "192.0.2.11"

    for _ in range(5):
        main.record_failed_login(client_ip)

    clock["now"] += main.LOGIN_RATE_WINDOW_SECONDS

    # Attempts have expired, so another login attempt is allowed.
    main.check_login_rate_limit(client_ip)


def test_successful_login_clears_failed_attempts():
    client_ip = "192.0.2.12"

    for _ in range(5):
        main.record_failed_login(client_ip)

    main.clear_login_attempts(client_ip)

    main.check_login_rate_limit(client_ip)


def test_login_attempts_are_separate_for_each_ip():
    blocked_ip = "192.0.2.13"
    allowed_ip = "192.0.2.14"

    for _ in range(5):
        main.record_failed_login(blocked_ip)

    with pytest.raises(HTTPException) as error:
        main.check_login_rate_limit(blocked_ip)

    assert error.value.status_code == 429

    # A different IP should not be blocked.
    main.check_login_rate_limit(allowed_ip)
