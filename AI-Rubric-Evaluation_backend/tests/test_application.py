from main import app


def test_application_loads():
    assert app is not None


def test_api_routes_are_registered():
    schema = app.openapi()
    paths = schema.get("paths", {})

    assert len(paths) > 0, "No API routes were registered"

    assert any(
        path.startswith("/api/")
        for path in paths
    ), "No API endpoints with the /api/ prefix were found"
