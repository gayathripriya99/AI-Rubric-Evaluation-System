from fastapi.testclient import TestClient
from main import app


def test_admin_analytics_requires_authentication():
    client = TestClient(app)

    response = client.get("/api/admin/analytics/summary")

    assert response.status_code in (401, 403), (
        f"Expected authentication rejection, got {response.status_code}: "
        f"{response.text}"
    )
